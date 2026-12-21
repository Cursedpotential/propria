"""Recoverable same-library retirement of one verified SMS Package."""
from pathlib import PurePosixPath

from server.studio.vault_tree import check_tree


async def relocate(vault, move, run_id, actor, *, restore=False):
    from server.studio.sms_vault import exclusive, record, require
    import re

    require(re.fullmatch(r"run_[0-9a-f]{12}", run_id), "Invalid run")
    folder = vault._path(move["manifest"]["path"]).parent.parent
    require(len(folder.parts) == 3 and ":" not in folder.name, "Invalid Package directory")
    originals = [m for m in move["members"] if m.get("role") == "original"]
    require(len(originals) == 1 and all(m is originals[0] or
            PurePosixPath(m["path"]).is_relative_to(folder / ".PACK") for m in move["members"]),
            "Package contains other files")
    target = PurePosixPath("/") / "Duplicates" / folder.parent.name / folder.name
    src, dst = (target, folder) if restore else (folder, target)
    op = "duplicate-" + run_id
    async def directory(path):
        entries = await vault.api("dir/", p=str(path.parent))
        matches = [x for x in entries if x["name"].casefold() == path.name.casefold()]
        if not matches:
            return None
        require(len(matches) == 1 and matches[0]["name"] == path.name and matches[0]["type"] == "dir",
                "Conflicting destination")
        return matches[0]["id"]

    from pathlib import Path
    import json
    import os
    with exclusive(move) as (_, publication), (Path(os.environ["PROPRIA_VAULT_JOURNAL"]) /
            (op + ".jsonl")).open("a+", encoding="utf8") as journal:
        journal.seek(0)
        last = None
        for line in journal:
            last = json.loads(line)
        prior = last and last.get("operation") == op
        entry = dict(operation=op, move=move["operation"], run_id=run_id, actor=actor,
                     library=vault.library, cell=move["cell"], package=move["package"],
                     source=str(src), destination=str(dst), original=originals[0],
                     size=originals[0]["size"], manifest=move["manifest"])
        if restore:
            require(prior and last["move"] == move["operation"], "Missing recovery intent")
        oid = await directory(src)
        if not oid:
            require(prior and last["move"] == move["operation"] and last["destination"] == str(dst)
                    and await directory(dst) == last["directory_id"], "Unconfirmed prior move")
            if last["event"] != "folder verified":
                record(journal, last, "folder verified", source_state="absent")
            return {"operation": op, "folder": str(dst), "directory_id": last["directory_id"]}
        if restore:
            require(oid == last["directory_id"], "Recovery folder changed")
        else:
            require(not publication or publication["event"] == "published", "Unfinished derivative")
            head = (await vault.api())["head_commit_id"]
            expected = [originals[0]]
            manifest = move["manifest"]
            if publication:
                require(publication["move"] == move["operation"], "Different publication")
                manifest = dict(manifest, commit=publication["manifest_commit"])
                from server.studio.sms_vault import checked_bytes
                raw = await checked_bytes(vault, manifest["path"], manifest["commit"])
                import hashlib
                require(hashlib.sha256(raw).hexdigest() == publication["manifest_digest"], "Unverified manifest")
                manifest["size"] = len(raw)
            check_tree(vault.library, head, [*expected, manifest])
            listing = await vault.api("dir/", p=str(folder))
            require({x["name"] for x in listing} == {PurePosixPath(originals[0]["path"]).name, ".PACK"},
                    "Unaccounted Package content")
            require(await directory(src) == oid, "Package changed")
        entry["directory_id"] = oid
        record(journal, entry, "folder move intent")
        try:
            await vault._parents(dst)
            require(not await directory(dst) and await directory(src) == oid, "Folder changed")
            response = await vault.client.post(vault.base + vault.repo + "fileops/move/",
                headers=vault.headers, params={"p": str(src.parent)},
                data={"dst_repo": vault.library, "dst_dir": str(dst.parent), "file_names": src.name})
            response.raise_for_status()
            require(await directory(dst) == oid and not await directory(src), "Move unverified")
        except Exception as exc:
            record(journal, entry, "folder move unresolved", failure=type(exc).__name__)
            raise
        record(journal, entry, "folder verified", source_state="absent")
        return {"operation": op, "folder": str(dst), "directory_id": oid}

async def finish(vault, move, req):
    import os
    import httpx
    from pathlib import Path
    from server.studio.sms_vault import metadata, require

    pin, rid = req["pin"], req["query"]
    import re
    require(re.fullmatch(r"run_[0-9a-f]{12}", rid), "Invalid run")
    index = await metadata(vault, move, "threads.json")
    if not index:
        return {"retired": False, "reason": "No complete thread inventory"}
    # No message text, previews or contact names cross the metadata boundary.
    projection = {k: index.get(k) for k in ("source", "schema", "claimed_count", "encountered_count")}
    projection["threads"] = [{"thread_key": t["thread_key"]} for t in index["threads"]]
    body = {"index": projection, "pin": pin, "key": pin["key"], "actor": req["actor"]}
    base = os.environ["PROPRIA_WORKER_PLATFORM_URL"].rstrip("/")
    require(base.startswith("https://"), "Private HTTPS endpoint required")
    token = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_text().strip()
    async with httpx.AsyncClient(timeout=90, trust_env=False) as client:
        async def reconcile():
            response = await client.post(f"{base}/v1/sms/runs/{rid}/duplicate-receipt", json=body,
                                         headers={"Authorization": "Bearer " + token})
            response.raise_for_status()
            return response.json()

        result = await reconcile()
        if not result.get("eligible") or not req.get("apply"):
            return result
        body["revision"] = result["revision"]
        body["receipt"] = await relocate(vault, move, rid, req["actor"])
        result = await reconcile()
        if not result.get("retired"):
            await relocate(vault, move, rid, req["actor"], restore=True)
        return result
