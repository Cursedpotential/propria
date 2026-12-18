"""One locked membership snapshot for a group of independently durable SMS receipts."""
import fcntl
import json
import os
import re

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from propria_containerkit.preview import PinnedPreviewUnavailable

from server.studio.move_journal import check, state, validate_file, validate_metadata, write_event
from server.studio.retained_sms import retained_sms
from server.studio.vault_retained import retained_plan


def replayed(fd, event):
    """Check the individual journal, including older retries and collisions outside this Cell."""
    try:
        handle = os.open(event["operation"] + ".jsonl", os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
    except FileNotFoundError:
        return False
    found = False
    with os.fdopen(handle, "rb") as rows:
        for line in rows:
            check(line.endswith(b"\n"), "Journal has a partial write")
            old = json.loads(line)
            check(old["cell"] == event["cell"] and old["package"] == event["package"],
                  "Journal identity collision")
            found |= old == event
    return found


def check_group(fd, vault, package, events):
    first = events[0]
    kind = first["event"]
    check(kind in ("transfer intent", "verified copy"), "Only retained attachment events can be batched")
    shared = ("event", "actor", "library", "xml_operation", "run_id")
    if kind == "verified copy":
        check(re.fullmatch("[0-9a-f]{40}", first["commit"]), "Invalid Seafile revision")
        shared += ("commit",)
    fields = set(shared) | {"cell", "package", "membership_revision", "time", "operation",
                            "source", "path", "size", "sha256", "record_hash"}
    seen = set()
    results = []
    for event in events:
        op = validate_metadata(vault, vault.cell, package, event, vault.revision)
        check(op not in seen and event.keys() == fields and event["source"] is None
              and type(event["size"]) is int and type(event["membership_revision"]) is int
              and all(event[key] == first[key] for key in shared), "Mixed or repeated attachment event")
        seen.add(op)
        results.append(dict(operation=op, event=kind, recorded=True, replayed=replayed(fd, event)))
    return results


def validate_parts(vault, package, events, results, data):
    """Use the same RAW selection and deterministic XML/record/part identities as the writer."""
    first = events[0]
    original, planned = retained_plan(data, first["library"])
    file, = data["files"]
    placed = vault.resolve(file["location"], [file["association_id"]], package)
    check(placed == original and original["operation"] == first["xml_operation"] and original["package"] == package
          and original["membership_revision"] == vault.revision and original["commit"]
          and original["size"] == original["source"]["size"]
          and vault.latest[original["operation"]] == original, "Expected the current verified XML")
    expected = {fields["operation"]: fields for fields in planned.values()}
    root = original["path"].rsplit("/", 1)[0] + "/"
    for event, result in zip(events, results):
        op = event["operation"]
        part = expected.get(op)
        check(part and all(event[k] == v for k, v in part.items()), "Attachment differs from retained selection")
        if not result["replayed"]:
            prior = vault.latest.get(op)
            if prior:
                check(prior["membership_revision"] == vault.revision and
                      all(prior[k] == v for k, v in part.items()), "Attachment intent changed")
            validate_file(vault, event, root)


def persist(fd, events, results):
    # An interrupted group may have a durable prefix. Exact retries skip those events.
    for event, result in zip(events, results):
        if not result["replayed"]:
            flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW
            with os.fdopen(os.open(event["operation"] + ".jsonl", flags, 0o600, dir_fd=fd), "ab") as out:
                write_event(out, event)
            os.fsync(fd)


async def append_parts(service, cell, package, events):
    fd = os.open(os.environ["PROPRIA_CELL_RECEIPTS"], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        await run_in_threadpool(fcntl.flock, fd, fcntl.LOCK_EX)
        vault = await run_in_threadpool(state, service.workspace, cell, package)
        results = await run_in_threadpool(check_group, fd, vault, package, events)
        if not all(item["replayed"] for item in results):
            check(package not in vault.moves, "Package already has a move receipt")
            page = await service.placement_status(package_id=package, limit=2, _journal_vault=vault)
            check(page["container_id"] == cell and page["membership_revision"] == vault.revision
                  and not page["next_cursor"] and len(page["files"]) == 1, "Expected one current SMS original")
            file, = page["files"]
            check(file["placed"] and file["expected_destination"] == file["location"]["key"]
                  and vault.members.get(file["association_id"]) == package,
                  "Missing original placement")
            data = dict(cell=cell, package=package, membership_revision=vault.revision, files=[file],
                        items={file["expected_destination"]: file["location"]},
                        verified={k: v for k, v in vault.verified.items() if v["package"] == package})
            data["retained_sms"] = await retained_sms(service.workspace, data)
            validate_parts(vault, package, events, results, data)
            head = await run_in_threadpool(service.workspace.get_container, cell)
            check(head and head["membership_revision"] == vault.revision, "Cell membership changed")
            await run_in_threadpool(persist, fd, events, results)
        return dict(recorded=True, results=results)
    except PinnedPreviewUnavailable as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
        raise HTTPException(409, "Incomplete or inconsistent retained receipt group") from exc
    finally:
        os.close(fd)
