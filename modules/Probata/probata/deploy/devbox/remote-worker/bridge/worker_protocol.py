"""A2A JSON-RPC endpoints for the existing remote devbox task registry."""
import asyncio
import hmac
import json
import os
import time
import uuid
from starlette.responses import JSONResponse

STATES = {"queued":"submitted","running":"working","interrupted":"failed","timed_out":"failed"}
PROFILES = {"devbox":"devbox-worker","codex":"remote-codex-worker","opencode":"remote-opencode-worker"}

def agent_card(profile, legacy):
    upstream = os.environ.get("REMOTE_WORKER_BASE_URL", "http://100.91.190.107:8787").rstrip("/") + "/a2a/" + ("" if profile == "devbox" else profile)
    result = {
        "name": PROFILES[profile], "version":"1.0.0",
        "description":"Delegate a devbox task using LiteLLM. The unified endpoint defaults to Codex. Select OpenCode with metadata.harness=opencode. Submit text or continue an input-required task.",
        "capabilities":{"streaming":False,"pushNotifications":False},
        "defaultInputModes":["text/plain"],"defaultOutputModes":["text/plain"],
        "skills":[{"id":"delegate","name":"Devbox delegation","description":"Execute a bounded task or answer a clarification on the same task.","tags":["coding","delegation"]}],
    }
    if legacy:
        result.update(url=upstream,protocolVersion="0.3.0",preferredTransport="JSONRPC",
                      securitySchemes={"bearer":{"type":"http","scheme":"bearer"}},security=[{"bearer":[]}])
    else:
        result.update(supportedInterfaces=[{"protocolBinding":"JSONRPC","protocolVersion":"1.0","url":upstream}],
                      securitySchemes={"bearer":{"httpAuthSecurityScheme":{"scheme":"Bearer"}}},
                      securityRequirements=[{"schemes":{"bearer":{"list":[]}}}])
    return result

def task_view(row, legacy=False):
    state = STATES.get(row['status'],row['status'])
    status = {"state":state if legacy else "TASK_STATE_"+state.upper().replace("-","_"),"timestamp":row["updated_at"]}
    result={"id":row['id'],"contextId":row['context_id'],"status":status,"metadata":{"harness":row["harness"]}}
    if legacy: result["kind"]="task"
    output=row['output'] or row['error']
    if output:
        part={"text":output}
        msg={"role":"agent" if legacy else "ROLE_AGENT","parts":[part],"taskId":row['id'],
             "contextId":row['context_id'],"messageId":str(uuid.uuid5(uuid.NAMESPACE_URL,row['id']+row["updated_at"]))}
        if legacy:
            msg["kind"]="message"
            part["kind"]="text"
        status["message"]=msg
        if state=="completed":
            result["artifacts"]=[{"artifactId":row['id'],"name":"result","parts":[part]}]
    return result

def install_routes(mcp, submit, conn, state_dir):
    token=(state_dir/"a2a-bearer").read_text().strip()

    def load(task_id, profile):
        with conn() as c:
            row = c.execute("SELECT * FROM tasks WHERE id=? AND a2a=1",(task_id,)).fetchone()
        if not row or (profile!="devbox" and row["harness"]!=profile):
            raise LookupError("Task not found")
        return row

    def profile_for(request):
        parts=request.url.path.strip("/").split("/")
        return parts[1] if len(parts)>1 and parts[1] in ("codex","opencode") else "devbox"

    async def card(request):
        return JSONResponse(agent_card(profile_for(request),request.headers.get("A2A-Version","").startswith("0.") or request.url.path.endswith("/agent.json")))

    def matches_secret(header, filename):
        if not header:
            return False
        try:
            expected=(state_dir/filename).read_text().strip()
        except FileNotFoundError:
            return False
        return bool(expected) and hmac.compare_digest(header.encode(),expected.encode())

    def authorized(headers):
        if hmac.compare_digest(headers.get("authorization","").encode(),("Bearer "+token).encode()):
            return True
        return (headers.get("x-litellm-user-id")=="default_user_id" and
                matches_secret(headers.get("x-propria-litellm-hop",""),"litellm-hop"))

    async def rpc(request):
        if not authorized(request.headers):
            return JSONResponse({"error":"Authentication required"},status_code=401,headers={"WWW-Authenticate":"Bearer"})
        profile=profile_for(request)
        req_id=None
        try:
            body=await request.json()
            if not isinstance(body,dict): raise ValueError("Expected JSON-RPC object")
            req_id=body.get("id")
            method=body.get("method","")
            params=body.get("params",{})
            legacy=method in ("message/send","tasks/get","agent/getAuthenticatedExtendedCard") or request.headers.get("A2A-Version","").startswith("0.")
            if method in ("GetExtendedAgentCard","agent/getAuthenticatedExtendedCard"):
                result=agent_card(profile,legacy)
            elif method in ("GetTask","tasks/get"):
                result=task_view(load(params["id"],profile),legacy)
            elif method in ("SendMessage","message/send"):
                msg=params["message"]
                text="\n".join(part["text"] for part in msg["parts"] if isinstance(part.get("text"),str))
                meta={**params.get("metadata",{}),**msg.get("metadata",{})}
                harness=meta.get("harness","codex") if profile=="devbox" else profile
                task_id=msg.get("taskId")
                if task_id:
                    previous=load(task_id,profile)
                    if "harness" in meta and meta["harness"]!=previous["harness"]:
                        raise ValueError("Harness cannot be changed during a task")
                write=meta.get("write_access",False)
                if not isinstance(write,bool): raise ValueError("write_access must be a boolean")
                msg_id=msg.get("messageId") or str(uuid.uuid4())
                if not isinstance(msg_id,str) or len(msg_id)>200: raise ValueError("Invalid messageId")
                submitted=submit(text,workspace=meta.get("workspace","."),write_access=write,harness=harness,
                                 message_id=msg_id,context_id=msg.get("contextId"),same_task=task_id)
                if "error" in submitted: raise ValueError(submitted["error"])
                config=params.get("configuration",{})
                blocking=config.get("blocking",True) if legacy else not config.get("returnImmediately",False)
                row=load(submitted["task_id"],profile)
                while blocking and row["status"] in ("queued","running"):
                    await asyncio.sleep(0.3)
                    row=load(submitted["task_id"],profile)
                task=task_view(row,legacy)
                result=task if legacy else {"task":task}
            else:
                return JSONResponse({"jsonrpc":"2.0","id":req_id,"error":{"code":-32601,"message":"Method not supported"}})
            return JSONResponse({"jsonrpc":"2.0","id":req_id,"result":result})
        except LookupError as exc:
            code=-32001 if type(exc) is LookupError else -32602
            err=str(exc)
        except (TypeError,ValueError,AttributeError) as exc:
            code,err=-32602,str(exc)
        return JSONResponse({"jsonrpc":"2.0","id":req_id,"error":{"code":code,"message":err}})

    for prefix in ("/a2a","/a2a/codex","/a2a/opencode"):
        for suffix in ("","/"):
            mcp.custom_route(prefix+suffix,methods=["POST"])(rpc)
        for filename in ("agent-card.json","agent.json"):
            mcp.custom_route(prefix+"/.well-known/"+filename,methods=["GET"])(card)
    mcp.custom_route("/.well-known/agent-card.json",methods=["GET"])(card)
