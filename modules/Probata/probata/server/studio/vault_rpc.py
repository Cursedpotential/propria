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
                        path = await revision(vault, json.loads(line))
                    reply = {"path": path}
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
