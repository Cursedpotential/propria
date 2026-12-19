"""Copy reviewed Cell Packages, verify Workbench, and optionally rerun saved SMS Keep decisions.

Plan entries use {"package": "<Package ID>", "retained_sms": true, "rerun_sms": true}.
Both switches are optional. The same plan and state file resume an interrupted batch.
"""

import argparse
import asyncio
import hashlib
import json
import os
import re
from pathlib import Path
from time import monotonic

import httpx

from server.studio.seafile_client import VaultClient
from server.studio.vault_transfer import stage


def load_plan(path):
    plan = json.loads(path.read_text())
    if not isinstance(plan, list) or not plan:
        raise ValueError("Plan must be a nonempty list of Packages")
    for item in plan:
        if (not isinstance(item, dict) or set(item) - {"package", "retained_sms", "rerun_sms"}
                or not isinstance(item.get("package"), str) or not re.fullmatch(r"pkg_[0-9a-f]+", item["package"])
                or any(type(item.get(flag, False)) is not bool for flag in ("retained_sms", "rerun_sms"))):
            raise ValueError("Invalid batch Package entry")
    if len({item["package"] for item in plan}) != len(plan):
        raise ValueError("A Package appears twice in the batch")
    return plan


async def read_get(client, url, **kwargs):
    for delay in (1, 2, 4):
        response = await client.get(url, **kwargs)
        if response.status_code not in (502, 503, 504):
            return response
        await asyncio.sleep(delay)
    return await client.get(url, **kwargs)


async def get_json(client, url, **kwargs):
    response = await read_get(client, url, **kwargs)
    response.raise_for_status()
    return response.json()


async def verify_package(client, base, cell, revision, package, move):
    if not move or (move["cell"], move["package"], move["membership_revision"]) != (cell, package, revision):
        raise ValueError("No completed move for the requested Cell revision")
    studio = base + "/api/studio/api"
    placement = await get_json(client, f"{studio}/packages/{package}/placement-status",
                               params={"verify": "head"})
    if (placement["container_id"], placement["membership_revision"], placement["package_status"]) != (
            cell, revision, "placed"):
        raise ValueError("Workbench placement did not match the completed move")
    filesystem = f"{studio}/containers/{cell}/filesystem"
    tree = await get_json(client, filesystem)
    files = {row["operation"]: row for row in tree["files"]
             if row["kind"] == "vault_file" and row["package_id"] == package}
    manifest = move["manifest"]
    if tree["membership_revision"] != revision or any(
            row["operation"] not in files or files[row["operation"]]["size"] != row["size"]
            for row in [*move["members"], manifest]):
        raise ValueError("Workbench filesystem is missing a verified Package file")
    entry = files[manifest["operation"]]
    link = await read_get(client, filesystem + "/content", params={"path": entry["path"],
                                                                  "operation": manifest["operation"]})
    if link.status_code != 307:
        raise ValueError("Workbench did not resolve the Package manifest")
    # The user-facing redirect is a signed download. Keep its URL out of batch output.
    async with client.stream("GET", link.headers["location"]) as response:
        if response.status_code != 200:
            raise ValueError(f"Package manifest download failed (HTTP {response.status_code})")
        digest = hashlib.sha256()
        size = 0
        async for chunk in response.aiter_bytes():
            size += len(chunk)
            if size > manifest["size"]:
                raise ValueError("Package manifest is larger than its receipt")
            digest.update(chunk)
    if size != manifest["size"] or digest.hexdigest() != manifest["sha256"]:
        raise ValueError("Workbench manifest bytes differ from the completed move")


def record_state(stream, key, value):
    stream.write(json.dumps({"move": key, "run": value}) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


async def rerun_sms(client, base, cell, package, move, stream, saved, holder):
    source, = [row for row in (await get_json(client, base + "/v1/sms/sources"))["items"]
               if row["cell_id"] == cell and row["package_id"] == package and row["holder"] == holder
               and row["processing_ready"]]
    original, = [row for row in move["members"]
                 if row["association_ids"] and Path(row["path"]).name == source["file_name"]]
    if original["size"] != source["size"]:
        raise ValueError("The Workbench SMS source differs from the completed move")
    key = move["operation"]
    if key not in saved:
        # The SMS API assigns a run ID. Persist the intent so an interrupted POST is never repeated blindly.
        record_state(stream, key, None)
        response = await client.post(base + "/v1/sms/runs", json={
            "cell_id": cell, "source_id": source["source_id"], "reviewed_version": original["commit"],
            "use_kept_threads": True,
        })
        if response.status_code in (400, 404, 409, 422):
            record_state(stream, key, "")
        response.raise_for_status()
        saved[key] = response.json()["run_id"]
        record_state(stream, key, saved[key])
    run = saved[key]
    if not run or not re.fullmatch(r"run_[0-9a-f]+", run):
        raise ValueError("A previous SMS submission has no confirmed run ID. Check Workbench before retrying.")
    while True:
        result = await get_json(client, f"{base}/v1/sms/runs/{run}")
        if result["status"] == "completed":
            return {key: result.get(key) for key in ("run_id", "rows_added", "rows_already_present",
                                                       "attachment_count")}
        if result["status"] not in ("running", "pending", "queued"):
            raise ValueError(f"SMS run {run} stopped in state {result['status']}")
        await asyncio.sleep(5)


async def execute(args, plan, stream, saved):
    base = os.environ["PROPRIA_WORKER_PLATFORM_URL"].rstrip("/")
    token = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_text().strip()
    headers = {"Authorization": "Bearer " + token}
    async with httpx.AsyncClient(timeout=None) as client, VaultClient.from_env() as vault:
        vault.base = os.environ["PROPRIA_SEAFILE_ORIGIN"].rstrip("/")
        for active in plan:
            package = active["package"]
            started = monotonic()
            journal = f"{base}/v1/studio/cells/{args.cell}/packages/{package}/move-receipts"
            state = await get_json(client, journal, headers=headers)
            if state["membership_revision"] != args.move_at_revision:
                raise ValueError(f"{package}: Cell membership revision changed")
            if not state.get("completed") and not args.verify_only:
                print(f"{package} copying", flush=True)
                await stage(argparse.Namespace(**vars(args), package=package,
                                               retained_sms=active.get("retained_sms", False),
                                               retire_manifest=None, inspect_cell=False,
                                               publish_manifest=False, repair_retained_operation=None),
                            vault, client)
                state = await get_json(client, journal, headers=headers)
            move = state.get("completed")
            print(f"{package} verifying Workbench", flush=True)
            await verify_package(client, base, args.cell, args.move_at_revision, package, move)
            run = None
            if active.get("rerun_sms") and not args.verify_only:
                print(f"{package} running saved SMS selection", flush=True)
                run = await rerun_sms(client, base, args.cell, package, move, stream, saved, args.sms_holder)
            print(json.dumps({"package": package, "move": move["operation"], "sms_run": run,
                              "seconds": round(monotonic() - started, 2), "status": "verified"}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cell", required=True)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--move-at-revision", type=int, required=True)
    parser.add_argument("--profile", action="append", required=True, metavar="SCHEME=ALIAS")
    parser.add_argument("--concurrency", type=int, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True,
                        help="Private local batch journal. Reuse it when resuming.")
    parser.add_argument("--sms-holder", help="Configured holder for saved SMS decisions")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"ctr_[0-9a-f]+", args.cell) or args.move_at_revision < 1 or args.concurrency < 1:
        parser.error("Provide a valid Cell, positive revision and positive concurrency")
    args.profile = dict(value.split("=", 1) for value in args.profile)
    plan = load_plan(args.plan)
    if not args.verify_only and any(item.get("rerun_sms") for item in plan) and not args.sms_holder:
        parser.error("--sms-holder is required for saved SMS decisions")
    # A single owner runs the writer. The lock also prevents overlapping resumes of this batch.
    import fcntl

    with open(args.state, "a+", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        stream.seek(0)
        saved = {entry["move"]: entry["run"] for entry in map(json.loads, stream)}
        saved = {move: run for move, run in saved.items() if run != ""}
        asyncio.run(execute(args, plan, stream, saved))


if __name__ == "__main__":
    main()
