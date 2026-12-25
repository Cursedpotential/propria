"""Record verified storage operations in Studio's existing per-operation journal."""

import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from propria_containerkit.metadata_paths import PACKAGE_METADATA
from propria_containerkit.preview import PinnedPreviewUnavailable
from propria_containerkit.workspace import digest_id

from server.studio.cell_vault import CellVault


def check(ok, detail):
    if not ok:
        raise HTTPException(409, detail)


def state(workspace, cell, package):
    vault = CellVault(workspace, cell)
    check(package is None or package in vault.members.values(), "Package is outside current Cell membership")
    return vault


def snapshot(workspace, cell, package):
    vault = state(workspace, cell, package)
    try:
        completed = vault.require_completed(package)
    except PinnedPreviewUnavailable as exc:
        if exc.status != 409:
            raise
        completed = None
    return dict(cell=cell, package=package, membership_revision=vault.revision,
                home={k: vault.home[k] for k in ("folder", "prefix", "bucket")},
                latest={k: v for k, v in vault.latest.items() if v.get("package") == package},
                verified={k: v for k, v in vault.verified.items() if v.get("package") == package},
                completed=completed)


def cell_snapshot(workspace, cell):
    from propria_containerkit.membership import MembershipStore
    from propria_containerkit.metadata_paths import CELL_METADATA

    if not workspace.get_created_container(cell):
        raise HTTPException(404, "Unknown Cell")
    vault = CellVault(workspace, cell)
    header = MembershipStore(workspace)._revision(cell)
    check(header["revision"] == vault.revision, "Cell membership changed")
    root = "/" + vault.home["folder"] + "/" + CELL_METADATA + "/"

    def scoped(rows):
        return {op: row for op, row in rows.items()
                if row.get("package") is None and row["path"].startswith(root)}

    return dict(cell=cell, package=None, membership_revision=vault.revision,
                membership_revision_id=header["unit_id"], membership_digest=header["digest"],
                package_ids=sorted(set(vault.members.values()) - {None, ""}),
                home={k: vault.home[k] for k in ("folder", "prefix", "bucket")},
                latest=scoped(vault.latest), verified=scoped(vault.verified))


async def cell_inventory(service, home_prefix):
    """Keep each configured source version distinct, even for equal relative paths."""
    from propria_containerkit.metadata_paths import CELL_METADATA
    from server.studio.placement_locations import active_stores

    prefix = home_prefix + CELL_METADATA + "/"
    items = []
    for scheme, bucket in sorted(active_stores(service.env)):
        async with service.object_store(scheme, bucket) as store:
            marker = version = None
            while True:
                page = await store.list_versions(prefix, delimiter=None, key_marker=marker,
                                                 version_id_marker=version, max_keys=500)
                for obj in page.versions:
                    check(obj.key.startswith(prefix) and obj.version_id and obj.version_id != "null",
                          "Invalid Cell metadata source")
                    head = await store.head_optional(obj.key)
                    check(head and head["version"] == obj.version_id, "Cell metadata version changed")
                    items.append(dict(storage_scheme=scheme, bucket=bucket, key=obj.key,
                                      version=obj.version_id, size=head["size"], sha256=head.get("sha256")))
                marker, version = page.next_key_marker, page.next_version_marker
                if not marker:
                    break
    return items


def validate_file(vault, event, root, pending=None):
    op = event["operation"]
    kind = event["event"]
    path = event["path"]
    source = event["source"]
    check(path.startswith(root) and not any(p in ("", ".", "..") for p in path[1:].split("/"))
          and not re.search(r'[\x00-\x1f\\"]', path), "Path outside Package")
    if source is not None:
        key = source["key"]
        identity_key = vault.home["prefix"] + path.split("/", 2)[2]
        check((pending is not None or key == identity_key) and
              all(source[k] for k in ("bucket", "storage_scheme", "version")) and
              type(source["size"]) is int and source["size"] >= 0 and
              op == digest_id("seafile", event["cell"], identity_key, source["version"], event["library"], path),
              "Transfer identity differs from its source pin")
    previous = vault.latest.get(op)
    if previous:
        check(all(event[k] == previous.get(k) for k in ("library", "cell", "package", "path", "source")),
              "Operation already belongs to another source or destination")
        check(previous["event"] != "source removal verified", "Operation already retired")
    if kind == "transfer intent":
        check(op not in vault.verified and (not previous or previous["event"] == "failed"),
              "Transfer already started")
        if source is None:
            check(type(event["size"]) is int and event["size"] >= 0 and
                  re.fullmatch("[0-9a-f]{64}", event["sha256"]), "Generated file needs size and digest")
        return
    check(previous, "Missing transfer intent")
    if kind == "failed":
        check(previous["event"] in ("transfer intent", "source removal intent"), "No in-flight operation")
        return
    if kind == "verified copy":
        check(previous["event"] == "transfer intent" and event["commit"]
              and re.fullmatch("[0-9a-f]{64}", event["sha256"]), "Unverified transfer")
        expected = source if source is not None else previous
        check(type(event["size"]) is int and expected["size"] == event["size"]
              and (not expected.get("sha256") or expected["sha256"] == event["sha256"]),
              "Destination size or digest mismatch")
        check(not source or not source.get("provider_md5") or
              (event.get("source_md5") == source["provider_md5"] and event.get("source_state") == "present"),
              "Provider checksum verification missing")
        return
    if source is not None and (source["storage_scheme"] == "seafile" or source.get("retain_source")):
        raise ValueError("In-place source must never be removed")
    verified = vault.verified.get(op)
    check(source and verified and all(event[k] == verified[k] for k in ("commit", "size", "sha256")),
          "Removal needs a verified copy")
    if kind == "source removal intent":
        check(previous["event"] in ("verified copy", "failed"), "Removal is already in progress")
        return
    check(kind == "source removal verified" and previous["event"] == "source removal intent"
          and event["source_state"] == "absent", "Removal has no matching intent or proof")


def validate_metadata(vault, cell, package, event, revision):
    check(event["cell"] == cell and event["package"] == package and
          revision == vault.revision == event["membership_revision"], "Stale Package revision")
    check(all(isinstance(event[k], str) and event[k].strip() for k in ("time", "actor", "operation"))
          and str(UUID(event["library"])) == event["library"], "Invalid operation metadata")
    op = event["operation"]
    check(re.fullmatch("[0-9a-f]{32}", op), "Invalid operation ID")
    return op


def write_event(out, event):
    out.write(json.dumps(event, separators=(",", ":"), allow_nan=False).encode() + b"\n")
    out.flush()
    os.fsync(out.fileno())


def pending_snapshot(workspace, plan):
    """Bind normal receipt validation to the reviewed future revision in memory."""
    vault = CellVault(workspace, plan["cell"])
    package = plan["package"]
    check(vault.home["folder"] == plan["cell_folder"] and vault.home["prefix"] == plan["home"],
          "Cell destination changed")
    expected = {row["association_id"]: row["container_relative_path"] for row in plan["associations"]}
    activated = {aid for aid, pid in vault.members.items() if pid == package} == set(expected)
    check((not activated and vault.revision == plan["base_revision"]
           and vault.head["membership_revision_id"] == plan["base_revision_id"])
          or (activated and vault.revision == plan["membership_revision"]),
          "Cell changed while placing this Package")
    vault.revision = plan["membership_revision"]
    if not activated:
        vault.members.update({aid: package for aid in expected})
    return vault, expected, activated


def pending_items(plan):
    prefix = plan["home"]
    return {
        row["destination"]: {"storage_scheme": plan["source_storage"]["storage_scheme"],
                             "bucket": row["bucket"], "key": row["key"],
                             "version": row["b2_version"], "size": row["size"],
                             "sha256": row.get("indexed_source", {}).get("sha256"),
                             **({"retain_source": True, "provider_md5": row["indexed_source"]["provider_md5"]}
                                if row.get("indexed_source", {}).get("retain_source") else {}),
                             **({"native_file_id": row["indexed_source"]["native_file_id"]}
                                if plan["source_storage"]["storage_scheme"] == "seafile" else {})}
        for row in plan["files"] if row["destination"].startswith(prefix)
    }


def validate_pending_file(vault, event, root, plan):
    path = event["path"]
    src = event["source"]
    if src is not None:
        key = plan["home"] + path.split("/", 2)[2]
        check(pending_items(plan).get(key) == src, "Source and destination differ from approved plan")
    elif event.get("archive_operation"):
        from server.studio.vault_archive import archive_member_fields

        check(plan.get("extract_archive") is True, "Archive extraction was not approved")
        original = vault.verified[event["archive_operation"]]
        scope = plan.get("archive_members")
        check(original["package"] == plan["package"] and original["source"] in pending_items(plan).values()
              and (original["source"]["storage_scheme"] == "seafile" or
                   scope and original["source"].get("retain_source") is True),
              "Archive source is not the approved original")
        if scope:
            selected = [item for item in scope if item["member"] == event["archive_member"]]
            check(len(selected) == 1 and all(event.get(k) == selected[0][k] for k in ("size", "sha256"))
                  and event.get("archive_crc32") == selected[0]["crc32"], "Derivative outside selected archive scope")
        fields = archive_member_fields(original, event["archive_member"], event["size"], event["sha256"])
        check(all(event.get(k) == v for k, v in fields.items()), "Archive derivative differs from original")
    else:
        check(path in {f"{root}{PACKAGE_METADATA}/package.yaml", f"{root}{PACKAGE_METADATA}/manifest.json"}
              and event["operation"] == digest_id(
                  "metadata", event["library"], path, plan["operation"], event["sha256"]),
              "Expected generated Package metadata")
    validate_file(vault, event, root, pending=plan)


def append(workspace, cell, package, event, revision, folder, associations, *, pending=None, revalidation_plan=None):
    """Serialize check and append. A retry of a recorded event does not advance the journal."""
    ledger = Path(os.environ["PROPRIA_CELL_RECEIPTS"])
    fd = os.open(ledger, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if pending is None:
            vault = state(workspace, cell, package)
        else:
            vault, associations, _ = pending_snapshot(workspace, pending)
            check(event.get("actor") == pending["actor"], "Placement actor changed")
        if revalidation_plan is not None:
            from server.studio.vault_revalidation import guard_append

            check(pending is None and event.get("revalidation"), "Invalid revalidation operation")
            if guard_append(vault, event, revalidation_plan):
                return {"operation": event["operation"], "event": event["event"], "recorded": True, "replayed": True}
        else:
            check("revalidation" not in event, "Use the verified revalidation operation")
        op = validate_metadata(vault, cell, package, event, revision)
        root = "/" + vault.home["folder"] + "/" + folder + "/"
        if package is None:
            check(event["event"] in ("transfer intent", "verified copy", "failed"),
                  "Only Cell metadata copy events are supported")
        if event["event"] == "completed move":
            name = "move-" + hashlib.sha256((cell + "/" + package).encode()).hexdigest() + ".jsonl"
        else:
            check("contract" not in event, "Invalid file event")
            name = op + ".jsonl"
        flags = os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW
        with os.fdopen(os.open(name, flags, 0o600, dir_fd=fd), "a+b") as out:
            out.seek(0)
            for line in out:
                check(line.endswith(b"\n"), "Journal has a partial write")
                old = json.loads(line)
                check(old["cell"] == cell and old.get("package") == package, "Journal identity collision")
                if old == event:
                    return {"operation": op, "event": event["event"], "recorded": True, "replayed": True}
            if event["event"] == "completed move":
                check(event["manifest"]["path"] == f"{root}{PACKAGE_METADATA}/manifest.json", "Wrong Package manifest")
                expected = {a for a, pid in vault.members.items() if pid == package}
                check(set(associations) == expected, "Membership changed")
                if pending and pending.get("archive_members"):
                    from server.studio.vault_archive import archive_member_fields

                    original, = [row for row in vault.verified.values()
                                 if row.get("package") == package and row.get("source") in pending_items(pending).values()]
                    wanted = {archive_member_fields(original, item["member"], item["size"], item["sha256"])["operation"]
                              for item in pending["archive_members"]}
                    derived = [row for row in event["members"] if row.get("archive_operation")]
                    check(all(all(row.get(k) == vault.verified[row["operation"]].get(k)
                                  for k in ("archive_operation", "archive_member", "archive_crc32"))
                              for row in derived), "Archive lineage differs from verified receipt")
                    actual = {row["operation"] for row in derived}
                    failed = {op for op, row in vault.latest.items() if row.get("package") == package
                              and row.get("archive_operation") and row["event"] == "failed"}
                    check(not actual & failed and actual | failed == wanted, "Selected archive receipt inventory differs")
                vault._check_move(event, expected)
                for item in event["members"]:
                    for aid in item.get("association_ids", []):
                        check("/" + vault.home["folder"] + "/" + associations[aid] == item["path"],
                              "Member path mismatch")
            elif pending is not None:
                validate_pending_file(vault, event, root, pending)
            else:
                validate_file(vault, event, root)
            write_event(out, event)
        os.fsync(fd)
        return {"operation": op, "event": event["event"], "recorded": True, "replayed": False}
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
        raise HTTPException(409, "Incomplete or inconsistent vault receipt") from exc
    finally:
        os.close(fd)


def append_archive_batch(workspace, plan, events):
    """Validate and persist one group against one pending membership snapshot."""
    from server.studio.retained_journal import persist, replayed

    fd = os.open(os.environ["PROPRIA_CELL_RECEIPTS"], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        vault, _, activated = pending_snapshot(workspace, plan)
        check(not activated and plan.get("extract_archive") is True and 0 < len(events) <= 128,
              "Not an active approved archive extraction")
        root = "/" + vault.home["folder"] + "/" + plan["definition"]["folder"] + "/"
        results = []
        seen = set()
        for event in events:
            op = validate_metadata(vault, plan["cell"], plan["package"], event, plan["membership_revision"])
            check(op not in seen and event["actor"] == plan["actor"]
                  and event["source"] is None and event.get("archive_operation")
                  and event["event"] in ("transfer intent", "verified copy"), "Invalid archive receipt group")
            seen.add(op)
            prior = replayed(fd, event)
            if not prior:
                validate_pending_file(vault, event, root, plan)
            results.append(dict(operation=op, event=event["event"], recorded=True, replayed=prior))
        persist(fd, events, results)
        return {"recorded": True, "results": results}
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
        raise HTTPException(409, "Incomplete or inconsistent archive receipt group") from exc
    finally:
        os.close(fd)
