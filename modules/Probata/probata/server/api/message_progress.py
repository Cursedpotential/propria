"""Native imports use Temporal's durable execution and result as the task and receipt."""
import asyncio
import hashlib
import json
import os
from urllib.parse import urlsplit

from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from server import temporal_bridge as bridge

PREFIX = "sms-import-"


async def submit(request, payload, package, names, queue):
    native = payload["native"]
    identity = [package, payload["source_b2_version_id"], native]
    workflow_id = PREFIX + hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    name = names["process_workflow"]
    env = {**os.environ, "PROPRIA_WORKSPACE_WORKFLOW_QUEUE": queue}
    memo = {"package": package, "format": native["format"], "expected": native["expected_count"]}
    try:
        # Persist the background worker's queue in the history before routing
        # the import itself to the separate file-host worker.
        payload = {**payload, "message_index_queue": bridge.queue()}
        handle = await bridge.start(name, payload, workflow_id, env=env, memo=memo)
        if "respond-async" in request.headers.get("prefer", "").lower():
            return JSONResponse({"operation_id": workflow_id, **memo}, status_code=202,
                                headers={"Location": f"/v1/activity/{workflow_id}"})
        answer = await bridge.wait_for_result(handle, name, workflow_id, float(names["process_seconds"]), env)
        return decode(answer)
    except bridge.BridgeError as exc:
        raise HTTPException(exc.http_status, exc.message) from None


def decode(value):
    return json.loads(value) if isinstance(value, (bytes, str)) else value


async def add_receipt(row):
    if row["status"] not in ("completed", "failed"):
        return
    from server.api.sms_routes import NAMES
    if row["workflow_type"] != NAMES["process_workflow"]:
        return
    client = await bridge.connect()
    handle = client.get_workflow_handle(row["workflow_id"], run_id=row["run_id"])
    try:
        answer = decode(await bridge.wait_for_result(handle, row["workflow_type"], row["workflow_id"], 15))
        row["result"] = {"package": answer.get("package"), "native": answer.get("native")}
    except bridge.BridgeError as exc:
        if exc.kind != "failed":
            raise
        row["failure"] = exc.message


def register_progress(app, workflow_type):
    @app.websocket("/v1/activity/messages/live")
    async def live(socket: WebSocket):
        from app.runtime.auth import authentication_middleware
        from server.api.cell_routes import owner
        from starlette.requests import Request
        from starlette.responses import Response

        if urlsplit(socket.headers.get("origin", "")).netloc != socket.headers.get("host"):
            await socket.close(code=1008)
            return
        request = Request({**socket.scope, "type": "http", "method": "GET"})
        async def authenticated(req):
            owner(req)
            return Response(status_code=204)
        try:
            response = await authentication_middleware(request, authenticated)
            if response.status_code != 204:
                raise HTTPException(403)
        except HTTPException:
            await socket.close(code=1008)
            return
        await socket.accept()
        query = f'WorkflowType="{workflow_type}"'
        prior, done = None, {}
        try:
            while True:
                rows, more = await bridge.list_executions(query, limit=20, include_task=True)
                async def enrich(row):
                    run = row["run_id"]
                    if run in done:
                        row.update(done[run])
                    elif row["status"] == "running":
                        detail = await bridge.describe(row["workflow_id"])
                        if detail["run_id"] == run and detail["status"] == "running":
                            row.update(detail)
                    else:
                        await add_receipt(row)
                for start in range(0, len(rows), 5):
                    await asyncio.gather(*(enrich(row) for row in rows[start:start + 5]))
                done = {row["run_id"]: row for row in rows if "result" in row or "failure" in row}
                if rows != prior:
                    await socket.send_json({"items": rows, "truncated": more})
                    prior = rows
                try:
                    await asyncio.wait_for(socket.receive_text(), 2 if any(
                        row["status"] == "running" for row in rows) else 10)
                except asyncio.TimeoutError:
                    pass
        except WebSocketDisconnect:
            return
        except bridge.BridgeError:
            await socket.close(code=1013)
