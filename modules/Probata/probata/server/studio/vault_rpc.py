"""Serve pinned Studio reads on the file host, beside the existing Go worker."""
import asyncio
import hmac
import json
import os
import signal
from pathlib import Path

from server.studio.seafile_client import VaultClient
from server.studio.vault_links import transfer_path
from server.studio.vault_tree import check_tree


async def revision(vault, item):
    # The authenticated Platform has already matched this member to the completed move.
    if item["library"] != vault.library or item["role"] not in ("original", "dependency"):
        raise ValueError("Invalid library member")
    path = str(vault._path(item["path"]))
    head = (await vault.api())["head_commit_id"]
    await asyncio.to_thread(check_tree, vault.library, head, [item])
    link = await vault.api("file/revision/", p=path, commit_id=item["commit"])
    return transfer_path(vault.transfer(link))


async def selection(vault, request):
    # The Platform has expanded this owner selection through the configured provider.
    # Pin only the managed library; never treat an arbitrary WebDAV path as a version.
    info = await vault.api()
    if request["library_name"] != info["name"]:
        raise ValueError("Selection is not in the managed Cell library")
    head = info["head_commit_id"]
    entries = request["files"]
    if not entries or len(entries) > 64:
        raise ValueError("Invalid native selection batch")
    listings = {}
    pins = []
    for entry in entries:
        path = vault._path(entry["path"])
        if len(path.parts) < 4 or any(part.startswith(".") for part in path.parts[1:]):
            raise ValueError("Select whole files under an existing Cell Package folder")
        parent = str(path.parent)
        if parent not in listings:
            listings[parent] = {row["name"]: row for row in await vault.api("dir/", p=parent)}
        row = listings[parent].get(path.name)
        if not row or row["type"] != "file" or row["size"] != entry["size"]:
            raise ValueError("Selected file changed")
        pins.append({"path": str(path), "size": row["size"], "file_id": row["id"]})
    if (await vault.api())["head_commit_id"] != head:
        raise ValueError("Vault changed while pinning selection")
    return {"library": vault.library, "commit": head, "files": pins}


async def main():
    token = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_bytes().strip()
    slots = asyncio.Semaphore(int(os.environ["PROPRIA_VAULT_ACTIVITY_SLOTS"]))
    peer = os.environ["STUDIO_READ_PEER"]
    port = int(os.environ["STUDIO_READ_PORT"])

    async def serve(reader, writer):
        try:
            if writer.get_extra_info("peername")[0] != peer:
                return
            auth = await asyncio.wait_for(reader.readline(), 5)
            if not token or not hmac.compare_digest(auth.rstrip(), token):
                return
            while line := await asyncio.wait_for(reader.readline(), 90):
                try:
                    async with slots, asyncio.timeout(30):
                        request = json.loads(line)
                        if request.get("operation") == "native_selection":
                            reply = await selection(vault, request)
                        else:
                            reply = {"path": await revision(vault, request)}
                except (KeyError, ValueError, TypeError):
                    reply = {"error": 409}
                except Exception:
                    reply = {"error": 503}
                writer.write(json.dumps(reply).encode() + b"\n")
                await writer.drain()
        except (OSError, ValueError, TimeoutError):
            pass
        finally:
            writer.close()

    async with VaultClient.from_env() as vault:
        async with await asyncio.start_server(serve, "0.0.0.0", port, limit=16384):
            worker = await asyncio.create_subprocess_exec("sms-vault-worker")
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGINT, signal.SIGTERM):
                loop.add_signal_handler(sig, worker.send_signal, sig)
            return await worker.wait()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
