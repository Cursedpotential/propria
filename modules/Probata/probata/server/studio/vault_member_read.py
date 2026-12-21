"""Read a pinned original on the file host using the existing Cell vault client."""
import asyncio
import json
import os
import sys

from server.studio.seafile_client import VaultClient
from server.studio.sms_vault import current_move, read_source, require


async def read_member(request, out):
    pin = request["pin"]
    move = await current_move(pin, studio=True)
    member, = (item for item in move["members"]
               if item["operation"] == pin["member_operation"])
    require(member["role"] in ("original", "dependency") and member["association_ids"]
            and all(member[key] == pin[key] for key in ("path", "commit", "size", "sha256")),
            "The original has changed since the Package was selected")
    async with VaultClient.from_env() as vault:
        require(vault.library == move["library"], "Wrong Cell library")
        if "end" not in request:
            await read_source(vault, pin, out)
            return
        start, end = request["start"], request["end"]
        require(0 <= start < end <= pin["size"], "Range outside the original")
        async with vault.read(pin["path"], pin["commit"], f"bytes={start}-{end - 1}") as response:
            require(response.headers.get("content-range") == f"bytes {start}-{end - 1}/{pin['size']}",
                    "The original range changed")
            remaining = end - start
            async for data in response.aiter_bytes():
                remaining -= len(data)
                require(remaining >= 0, "Oversized original range")
                out.write(data)
            require(remaining == 0, "Incomplete original range")


if __name__ == "__main__":
    try:
        request = json.loads(sys.stdin.buffer.readline(65536))
        asyncio.run(asyncio.wait_for(read_member(request, sys.stdout.buffer),
                                     timeout=float(os.environ["SMSRAW_IO_SECONDS"])))
    except Exception:
        sys.exit("Vault original verification failed")
