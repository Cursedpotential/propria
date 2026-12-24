"""Server-only JavaScript SDK transport for bounded message projections.

Connection configuration is the existing canonical AnalysisDBConfig. No JS
SDK or database credential is sent to the browser, and no new listener exists.
The parent authenticated SMS route controls the read-only statements.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from server.analysis.surreal_client import AnalysisDBConfig, AnalysisDBQueryError

# In the compiled API image the SDK package is a server runtime artifact. In a
# source checkout it lives with the Workbench module (npm ci + tsc required).
_PACKAGE = Path(__file__).resolve().parents[2] / "modules" / "workbench" / "message-sdk"
_SCRIPT = _PACKAGE / "dist" / "index.js"
# Each request owns a short-lived isolated SDK session. Bound concurrency so a
# browser cannot exhaust the existing API process with parallel page requests.
_SLOTS = asyncio.Semaphore(4)


async def read_message_sdk(
    statements: tuple[str, ...], config: AnalysisDBConfig, *,
    variables: dict[str, Any] | None = None, window: dict[str, Any] | None = None,
) -> list[Any]:
    if not statements or any(not s.lstrip().upper().startswith("SELECT ") for s in statements):
        raise AnalysisDBQueryError("Message SDK only accepts server-defined SELECT projections")
    if not _SCRIPT.is_file():
        raise AnalysisDBQueryError("Workbench message SDK runtime is not built")
    payload = json.dumps({
        "connection": {
            "url": config.rpc_url,
            "namespace": config.namespace,
            "database": config.database,
            "authentication": config.signin_params(),
        },
        "statements": statements,
        "variables": variables or {},
        "window": window,
    }, ensure_ascii=False).encode("utf-8")
    async with _SLOTS:
        try:
            process = await asyncio.create_subprocess_exec(
                "node", str(_SCRIPT), "--stdio",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError:
            raise AnalysisDBQueryError("Workbench message SDK runtime could not start") from None
        try:
            stdout, _stderr = await asyncio.wait_for(process.communicate(payload), timeout=45)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            if process.returncode is None:
                process.kill()
                await process.wait()
            raise
    if process.returncode:
        raise AnalysisDBQueryError("Workbench message SDK read failed")
    try:
        result = json.loads(stdout)["result"]
        if not isinstance(result, list) or len(result) != len(statements):
            raise ValueError("Unexpected SDK response shape")
        return result
    except (ValueError, KeyError, TypeError):
        raise AnalysisDBQueryError("Workbench message SDK response was invalid") from None
