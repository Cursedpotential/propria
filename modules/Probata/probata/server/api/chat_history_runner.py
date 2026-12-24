"""One bounded invocation boundary for the existing private Chat History binary."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import HTTPException

_read_slots = asyncio.Semaphore(4)
_agent_slots = asyncio.Semaphore(2)


async def call_chat_history(op: str, pin: dict, **fields) -> Any:
    data = json.dumps({"op": op, "pin": pin, **fields}, ensure_ascii=False).encode()
    async with _agent_slots if op == "ask" else _read_slots:
        try:
            process = await asyncio.create_subprocess_exec(
                "/usr/local/bin/chat-history",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
        except OSError:
            raise HTTPException(503, "The Chats retrieval runtime is unavailable") from None
        try:
            output, _ = await asyncio.wait_for(process.communicate(data), timeout=185)
        except TimeoutError:
            raise HTTPException(504, "The Chats read timed out") from None
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
    if process.returncode == 4:
        raise HTTPException(404, "That pinned span is unavailable in this knowledge view")
    if process.returncode == 5:
        raise HTTPException(502, "The Chats agent could not finish its model or source read")
    if process.returncode != 0:
        raise HTTPException(503, "The Chats index could not serve the pinned read")
    return json.loads(output)
