"""Classify a whole reviewed backup against retained rows, never just the latest run."""
import json
from pathlib import PurePosixPath


def review(run, siblings, index, links, owners):
    if run.get("status") != "completed" or not run.get("cache_flushed_at"):
        return "Export or cache flush incomplete"
    if run.get("rows_added") != 0:
        return "This export added data"
    if owners or any(x.get("status") != "completed" or x.get("rows_added") != 0 for x in siblings):
        return "Package has an active, unresolved or contributing run"
    if not index:
        return "Missing source inventory"
    def total(key):
        value = index.get(key)
        return int(value) if str(value).isdecimal() else None
    count = total("encountered_count")
    if not count or (run.get("selected_threads") and
                     (run.get("encountered_count") != count or run.get("claimed_count") != count)) or any(
            total(key) != count for key in ("claimed_count", "encountered_count")):
        return "Incomplete source or thread inventory"
    threads = index.get("threads") or []
    if not threads or any(t.get("decision") not in ("keep", "always_remove") for t in threads):
        return "Unreviewed threads remain"
    kept = {t["thread_key"] for t in threads if t["decision"] == "keep"}
    if kept != set(run.get("selected_threads") or []):
        return "Saved decisions differ from the export"
    if not (run.get("rows_already_present") == run.get("selected_count") == len(links)):
        return "Retained row count differs from the export"
    if any(not x["primary"] or x["primary"] == run["run_id"] or x["thread_key"] not in kept
           for x in links) or {x["thread_key"] for x in links} != kept:
        return "Missing independent RAW ownership"
    return None


async def assess(pin, run_id, index, table, sql):
    folder = PurePosixPath(pin.inside).parent.name + "/"
    cell = json.dumps(pin.cell_id)
    rid = json.dumps(run_id)
    siblings, links = await sql(
        "SELECT run_id, status, backup_holder, tables, source_file_size, source_b2_address, "
        "source_b2_version_id, rows_added, rows_already_present, cache_flushed_at, selected_count, "
        "encountered_count, claimed_count, selected_threads FROM run "
        f"WHERE cell_id = {cell} AND package_dir = {json.dumps(folder)}",
        f"SELECT run AS primary, thread_key FROM {table} WHERE runs CONTAINS {rid}")
    run = next((r for r in siblings if r["run_id"] == run_id), None)
    if not run or pin.proof["holder"] != "matt" or run.get("backup_holder") != pin.proof["holder"] or (
            run.get("tables") != [table] or run.get("source_file_size") != pin.size or
            (run.get("source_b2_address"), run.get("source_b2_version_id")) not in
            [(pin.address, pin.version), pin.original]):
        return "Run does not match the exact original"
    ids = json.dumps([r["run_id"] for r in siblings])
    owners, = await sql(f"SELECT id FROM {table} WHERE run IN {ids} LIMIT 1")
    return review(run, siblings, index, links, owners)
