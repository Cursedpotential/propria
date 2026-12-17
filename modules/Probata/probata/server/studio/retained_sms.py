"""Read exact retained SBV parts for an audited recovery. No imports or storage reads."""

import json
import re
from collections import Counter

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool

from server.studio.placement_locations import RECOVERY_KIND
from server.studio.sms_source import HOLDER_BY_CELL

DIGEST = re.compile(r"[a-f0-9]{64}")
PATH = re.compile(r"attachments/([^/]+)/([1-9][0-9]*)_(0|[1-9][0-9]*)_[^/]+")


def require(ok, detail):
    if not ok:
        raise HTTPException(409, detail)


def prior_source(workspace, cell, package, association, pin):
    """Join through both audit events. An old locator is an identity only."""
    from propria_containerkit.membership import MembershipStore

    membership = MembershipStore(workspace)
    rows = membership._rows("cs_audit", "kind = $kind AND container_id = $cid",
                            {"kind": RECOVERY_KIND, "cid": cell})
    matches = set()
    for row in rows:
        record = json.loads(row["receipt_json"])
        if (record.get("package_id") == package and record.get("association_id") == association
                and record.get("location") == pin):
            matches.add((record["previous_key"], record["previous_version"]))
    require(len(matches) == 1, "Expected one exact source recovery")
    old_key, old_version = matches.pop()
    require(old_key and old_version, "Missing previous source version")
    pubs = membership._rows("cs_audit", "kind = 'placement_publication' AND container_id = $cid", {"cid": cell})
    origins = set()
    for row in pubs:
        for member in json.loads(row["receipt_json"])["members"]:
            if (association in member["association_ids"] and member["package_id"] == package
                    and member["destination"] == old_key and member["destination_version"] == old_version):
                require(member["size"] == pin["size"] and
                        (not member.get("destination_sha256") or member["destination_sha256"] == pin["sha256"]),
                        "Previous placement conflicts with the recovered file")
                origins.add((member.get("storage_scheme"), member["bucket"]))
    require(len(origins) == 1, "Ambiguous previous publication")
    scheme, bucket = origins.pop()
    return scheme, f"{bucket}/{old_key}", old_version


async def recovered_run(workspace, cell, package, association, source, folder, holder):
    """Old runs may lack a holder. Require the bound Cell AND its single exact raw table."""
    from server.api.sms_routes import NAMES, RAW_TABLE, RUN_ID, _sql

    table = RAW_TABLE if holder == "matt" else NAMES["holder_raw_tables"].get(holder)
    require(holder and table and DIGEST.fullmatch(source.get("sha256") or ""), "Missing source or holder pin")
    scheme, address, version = await run_in_threadpool(prior_source, workspace, cell, package, association, source)
    fields = {"cell_id": cell, "source_b2_version_id": version, "source_file_size": source["size"],
              "package_dir": folder + "/", "status": "completed"}
    where = " AND ".join(f"{key} = {json.dumps(value)}" for key, value in fields.items())
    runs, = await _sql(f"SELECT run_id, source_b2_address, backup_holder, tables FROM run WHERE {where}")
    exact = []
    for run in runs:
        original, _, key = (run.get("source_b2_address") or "").partition(":")
        if key == address and original and (not scheme or scheme == original):
            require(run.get("backup_holder") in (None, holder) and run["tables"] == [table]
                    and RUN_ID.fullmatch(run["run_id"]), "Run conflicts with the Cell holder")
            exact.append(run["run_id"])
    require(len(exact) == 1, "Expected a single completed recovered run")
    return table, exact[0]


def parts_for_rows(rows):
    """SBV concatenates parts from several XML elements into a single RAW row."""
    records, paths = {}, {}
    for row in rows:
        source = row["source"]
        offsets = Counter()
        for part in row["parts"]:
            digest = part.get("record_hash")
            slot = offsets[digest]
            offsets[digest] += 1
            path, mime = part.get("path"), part.get("mime") or ""
            if not path and (not mime or mime.startswith("text/") or mime == "application/smil"):
                continue
            require(source.get("record_hash_canon") == "h2-rawelement-v1"
                    and source.get("pos") == f"element:{source['seq']}"
                    and DIGEST.fullmatch(digest or "") and digest in row["record_hashes"],
                    "Invalid retained element hash or position")
            if path:
                match = PATH.fullmatch(path)
                require(match and match[1] not in (".", "..") and "\\" not in path
                        and not any(ord(c) < 32 for c in path) and int(match[3]) == slot
                        and DIGEST.fullmatch(part.get("sha256") or "") and type(part.get("bytes")) is int
                        and part["bytes"] > 0, "Invalid retained part path or digest")
                seq = int(match[2])
                paths[f"{seq}:{slot}"] = path
            else:
                require(not part.get("bytes") and not part.get("sha256"), "Unlocated attachment")
                seq = source["seq"]
            require((seq == source["seq"]) == (digest == source["record_hash"]),
                    "Part does not belong to its source element")
            rec = records.setdefault(str(seq), {"record_hash": digest, "parts": []})
            require(rec["record_hash"] == digest and all(p["slot"] != slot for p in rec["parts"]),
                    "Conflicting retained part identity")
            rec["parts"].append({"slot": slot, "mime": mime, "bytes": part.get("bytes") or 0,
                                 "sha256": part.get("sha256") or "", "missing": not path})
    return records, paths


async def retained_sms(workspace, inventory):
    from server.api.sms_routes import _is_original_backup, _sql

    cell, package = inventory["cell"], inventory["package"]
    require(len(inventory["files"]) == 1, "Expected one SMS original")
    file, = inventory["files"]
    key = file["expected_destination"]
    require(file["package_id"] == package and file["placed"] and _is_original_backup(key)
            and file["path"].count("/") == 1 and key.endswith("/" + file["path"]), "Invalid backup placement")
    source = inventory["items"][key]
    head = await run_in_threadpool(workspace.get_created_container, cell)
    holder = HOLDER_BY_CELL.get(head["label"]) if head else None
    table, run = await recovered_run(workspace, cell, package, file["association_id"], source,
                                     file["path"].split("/")[0], holder)
    # Only the primary run owns the file. Other runs merely reference the same row.
    rows, = await _sql(
        "SELECT source, record_hashes, (parts ?? []).map(|$p| {path:$p.path,mime:$p.ct,"
        "sha256:$p.sha256,bytes:$p.bytes,record_hash:$p.record_hash}) AS parts "
        f"FROM {table} WHERE run = {json.dumps(run)} AND element = 'mms'"
    )
    records, paths = parts_for_rows(rows)
    return {"cell": cell, "package": package, "membership_revision": inventory["membership_revision"],
            "source": source, "run_id": run, "raw_table": table, "records": records, "paths": paths}

async def recovered_preview_run(workspace, pin):
    """Preview only. A recovered identity cannot authorize a Process or Run request."""
    from server.studio.cell_vault import CellVault

    def source_pin():
        vault = CellVault(workspace, pin.cell_id)
        move = vault.require_completed(pin.proof["package"])
        require(move["operation"] == pin.proof["operation"], "Package changed during preview")
        members = [m for m in move["members"] if m["operation"] == pin.proof["member_operation"]]
        require(len(members) == 1 and len(members[0]["association_ids"]) == 1,
                "Ambiguous original membership")
        member = members[0]
        original = vault.verified[member["operation"]].get("source") or {}
        require(original.get("sha256") == pin.proof["sha256"] and original.get("size") == pin.size,
                "Recovered original does not match the vault")
        return member["association_ids"][0], original

    association, source = await run_in_threadpool(source_pin)
    _, run = await recovered_run(workspace, pin.cell_id, pin.proof["package"], association, source,
                                 pin.inside.split("/", 1)[0], pin.proof["holder"])
    return run
