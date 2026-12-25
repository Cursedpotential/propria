"""Short, read-only requests over reusable private file-host connections."""
import asyncio
import json
import os
from pathlib import Path

from fastapi import HTTPException

from server.studio.vault_links import transfer_path


class RevisionReader:
    def __init__(self):
        self.address = os.getenv("STUDIO_READ_ADDRESS")
        self.idle = []

    async def path(self, move, item):
        if not item.get("association_ids") or item not in move["members"]:
            raise HTTPException(409, "Unknown Studio member")
        request = {k: item[k] for k in ("role", "path", "commit", "size")}
        request["library"] = move["library"]
        try:
            async with asyncio.timeout(35):
                result = await self._exchange(json.dumps(request).encode() + b"\n")
            if result.get("error") == 409:
                raise HTTPException(409, "The Studio file changed. Refresh the Package.")
            return transfer_path(result["path"])
        except (KeyError, OSError, ValueError, TimeoutError) as exc:
            raise HTTPException(503, "The Vault reader is unavailable") from exc

    async def native_selection(self, library_name, files):
        result = {}
        identity = None
        entries = list(files.items())
        try:
            for start in range(0, len(entries), 32):
                batch = entries[start:start + 32]
                payload = {"operation": "native_selection", "library_name": library_name,
                           "files": [{"path": path, "size": size} for path, size in batch]}
                async with asyncio.timeout(35):
                    reply = await self._exchange(json.dumps(payload).encode() + b"\n")
                if reply.get("error") == 409:
                    raise HTTPException(409, "Native selection changed or is outside the managed library.")
                current = (reply["library"], reply["commit"])
                if identity is not None and current != identity:
                    raise HTTPException(409, "Vault changed while preparing selection; select again.")
                identity = current
                if {row["path"]: row["size"] for row in reply["files"]} != dict(batch):
                    raise HTTPException(409, "Native selection differs from the provider listing.")
                for row in reply["files"]:
                    result[row["path"]] = dict(row, library=current[0], commit=current[1])
            return result
        except (KeyError, OSError, ValueError, TimeoutError, AttributeError) as exc:
            raise HTTPException(503, "The Vault selection reader is unavailable") from exc
        finally:
            self.close()

    async def _exchange(self, line):
        host, port = self.address.rsplit(":", 1)
        for attempt in range(2):
            reused = bool(self.idle)
            if reused:
                reader, writer = self.idle.pop()
            else:
                token = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_bytes().strip()
                reader, writer = await asyncio.open_connection(host, int(port))
                writer.write(token + b"\n")
            try:
                writer.write(line)
                await writer.drain()
                reply = await reader.readline()
                if not reply:
                    raise ConnectionError("Vault closed the connection")
                result = json.loads(reply)
            except OSError:
                writer.close()
                if not reused or attempt:
                    raise
                continue
            except BaseException:
                writer.close()
                raise
            if len(self.idle) < 3:
                self.idle.append((reader, writer))
            else:
                writer.close()
            return result

    def close(self):
        while self.idle:
            self.idle.pop()[1].close()
