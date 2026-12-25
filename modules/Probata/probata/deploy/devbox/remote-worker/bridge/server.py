#!/usr/bin/env python3
"""Remote Codex MCP - fixed devbox target, persistent bounded task registry."""
import json
import asyncio
import hmac
import time
from starlette.responses import JSONResponse
from devbox_runtime import devbox, opencode_run, MODEL
import os
import re
import sqlite3
import subprocess
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from mcp.server.fastmcp import FastMCP

ROOT = Path("/opt/remote-codex-mcp/state")
ROOT.mkdir(parents=True, exist_ok=True)
ROOT.chmod(0o700)
DB = ROOT / "tasks.sqlite3"
DEFAULT_WORKSPACE = "/home/kasm-user/agent-sandbox"
DOCKER = "/usr/bin/docker"
CODEX = "/home/kasm-user/.local/bin/codex-nim"
HOST = os.environ.get("REMOTE_CODEX_HOST", "100.91.190.107")
PORT = 8787
executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="codex")
lock = threading.RLock()
mcp = FastMCP("propria-remote-codex", host=HOST, port=PORT,
              streamable_http_path="/mcp", stateless_http=True, json_response=True)

def now():
    return datetime.now(timezone.utc).isoformat()

def conn():
    c = sqlite3.connect(str(DB), timeout=20)
    c.row_factory = sqlite3.Row
    return c

with conn() as c:
    c.execute("""CREATE TABLE IF NOT EXISTS tasks (
        id TEXT PRIMARY KEY, status TEXT NOT NULL, prompt TEXT NOT NULL,
        workspace TEXT NOT NULL, access TEXT NOT NULL, session_id TEXT,
        output TEXT, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    )""")
    additions = {"harness":"TEXT DEFAULT 'codex'", "context_id":"TEXT", "a2a":"INTEGER DEFAULT 0"}
    columns = {r["name"] for r in c.execute("PRAGMA table_info(tasks)")}
    for name, kind in additions.items():
        if name not in columns:
            c.execute(f"ALTER TABLE tasks ADD COLUMN {name} {kind}")
    c.execute("CREATE TABLE IF NOT EXISTS messages (id TEXT PRIMARY KEY, task_id TEXT NOT NULL, body TEXT NOT NULL)")
    c.execute("UPDATE tasks SET status='interrupted', updated_at=? WHERE status IN ('running','queued')", (now(),))

def update(task_id, **fields):
    fields["updated_at"] = now()
    with lock, conn() as c:
        c.execute("UPDATE tasks SET " + ",".join(k+"=?" for k in fields) + " WHERE id=?",
                  [*fields.values(), task_id])

def view(task_id, include_output=False):
    with lock, conn() as c:
        row = c.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        return {"error": "Task not found"}
    keys = ("id","status","workspace","access","session_id","created_at","updated_at","error")
    data = {k:row[k] for k in keys}
    if include_output:
        data["output"] = (row["output"] or "")[-20000:]
    return data

def check_workspace(relative):
    if not isinstance(relative,str) or len(relative) > 180 or not re.fullmatch(r"[A-Za-z0-9_./-]+",relative):
        raise ValueError("workspace must be a relative path with simple characters")
    parts = Path(relative).parts
    if relative.startswith("/") or ".." in parts or relative.startswith("-"):
        raise ValueError("workspace must stay inside /home/kasm-user")
    return DEFAULT_WORKSPACE if relative in (".", "") else "/home/kasm-user/" + relative.strip("/")

def extract_json_output(stdout):
    session = None
    messages = []
    for line in stdout.splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if obj.get("type") == "thread.started":
            session = obj.get("thread_id")
        item = obj.get("item") or {}
        if obj.get("type") == "item.completed" and item.get("type") == "agent_message":
            messages.append(item.get("text", ""))
    return session, "\n".join(messages)[-16000:]

def delegation_result(answer):
    candidate = answer.strip()
    if candidate.startswith("```") and candidate.endswith("```"):
        candidate = candidate.partition("\n")[2].removesuffix("```").strip()
    try:
        obj = json.loads(candidate)
    except ValueError:
        obj = None
    if isinstance(obj,dict) and obj.get("state") in ("input-required","completed") and isinstance(obj.get("text"),str):
        if obj["state"] == "input-required":
            return "input-required", obj["text"]
        candidate = obj["text"].strip()
        answer = obj["text"]
    if candidate.startswith("INPUT_REQUIRED:"):
        return "input-required", candidate.removeprefix("INPUT_REQUIRED:").strip()
    # Some models omit the response envelope and return only the clarifying question.
    if (len(candidate) < 700 and candidate.endswith("?") and
        re.match(r"(?i)^(which|what|where|when|who|should I|do you want|could you (?:specify|clarify|provide)|can you (?:specify|clarify|provide))\b",candidate)):
        return "input-required", candidate
    return "completed", answer

def execute(task_id, prompt, workspace, access, resume_session=None, harness="codex", a2a=False):
    try:
        update(task_id, status="running", error=None, output=None)
        box, _ = devbox()
        if a2a:
            prompt = ("You are running a two-way delegated task. Use your available tools as needed. "
                      "Return a JSON object as the final response, with exactly two string fields: "
                      "state (input-required if you need a reply before continuing; otherwise completed) "
                      "and text (your question or result). The caller only sees text. "
                      "A request for the caller to supply a missing value ALWAYS has state input-required. A standalone question you address to the caller pauses the task.\nRequest:\n" + prompt)
        if harness == "opencode":
            session, answer = opencode_run(box, workspace, prompt, resume_session)
        else:
            cmd = [DOCKER, "exec", "-i", "-u", "0", box, "/root/.local/libexec/propria-worker",
                   "workspace-write" if access=="write" else "read-only", workspace, resume_session or "new"]
            run = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                                 timeout=1800, encoding="utf-8", errors="replace")
            session, answer = extract_json_output(run.stdout)
            if run.returncode:
                errors = []
                for line in run.stdout.splitlines():
                    try:
                        obj = json.loads(line)
                        if obj.get("type") in ("error","turn.failed"):
                            errors.append(str(obj.get("message") or obj.get("error")))
                    except ValueError:
                        pass
                raise RuntimeError((errors[-1] if errors else run.stderr.strip()[-900:]) or f"Worker exit {run.returncode}")
            if not answer.strip():
                raise RuntimeError("Codex returned no final answer")
        status = "completed"
        if a2a:
            status, answer = delegation_result(answer)
        update(task_id, status=status, session_id=session or resume_session, output=answer)
    except Exception as exc:
        update(task_id, status="failed", error=f"{type(exc).__name__}: {str(exc)[:1000]}")

def submit(prompt, workspace=".", write_access=False, resume_session=None, harness="codex",
           context_id=None, message_id=None, same_task=None):
    if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>30000:
        return {"error":"Prompt must be 1-30000 characters"}
    if harness not in ("codex","opencode"):
        return {"error":"Unknown harness"}
    if write_access and harness == "opencode":
        return {"error":"OpenCode delegation supports its configured read-only agent"}
    if resume_session and not re.fullmatch(r"[a-zA-Z0-9_-]{8,100}",resume_session):
        return {"error":"Invalid session ID"}
    try:
        wd = check_workspace(workspace)
    except ValueError as exc:
        return {"error":str(exc)}
    access = "write" if write_access else "read-only"
    with lock, conn() as c:
        if message_id:
            previous = c.execute("SELECT task_id, body FROM messages WHERE id=?", (message_id,)).fetchone()
            if previous:
                if previous["body"] != prompt or (same_task and same_task != previous["task_id"]):
                    return {"error":"Message ID was reused for a different request"}
                return {"task_id":previous["task_id"]}
        if c.execute("SELECT COUNT(*) FROM tasks WHERE status IN ('queued','running')").fetchone()[0] >= 10:
            return {"error":"Task queue full"}
        task_id = same_task or str(uuid.uuid4())
        if same_task:
            row = c.execute("SELECT * FROM tasks WHERE id=? AND a2a=1",(same_task,)).fetchone()
            if not row:
                return {"error":"Task not found"}
            if context_id and row["context_id"] != context_id:
                return {"error":"Task belongs to a different context"}
            if row["status"] != "input-required":
                return {"error":"Only a task awaiting input can be continued"}
            harness, wd, access, resume_session = row["harness"], row["workspace"], row["access"], row["session_id"]
            if not resume_session:
                return {"error":"Missing native session for continuation"}
            c.execute("UPDATE tasks SET status='queued',output=NULL,error=NULL,updated_at=? WHERE id=?", (now(),task_id))
        else:
            c.execute("INSERT INTO tasks(id,status,prompt,workspace,access,session_id,created_at,updated_at,harness,context_id,a2a) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                      (task_id,"queued",prompt,wd,access,resume_session,now(),now(),harness,context_id or str(uuid.uuid4()),int(bool(message_id))))
        if message_id:
            c.execute("INSERT INTO messages VALUES(?,?,?)",(message_id,task_id,prompt))
        c.commit()
        executor.submit(execute,task_id,prompt,wd,access,resume_session,harness,bool(message_id))
    return {"task_id":task_id,"status":"queued","access":access,"workspace":wd}

@mcp.tool()
def codex_health() -> dict:
    """Check the remote Codex bridge and locate the running Coolify devbox."""
    try:
        _, name = devbox()
        return {"bridge":"ready","devbox_running":True,"container":name,"transport":"streamable-http","model":MODEL}
    except Exception as exc:
        return {"bridge":"ready","devbox_running":False,"error":str(exc)}

@mcp.tool()
def codex_start(prompt: str, workspace: str = ".", write_access: bool = False) -> dict:
    """Queue a Codex task on the open-weight Kasm devbox; read-only by default.
    workspace is a relative path inside /home/kasm-user; write_access allows workspace edits."""
    return submit(prompt,workspace,write_access)

@mcp.tool()
def codex_resume(session_id: str, prompt: str, workspace: str = ".", write_access: bool = False) -> dict:
    """Resume a prior remote Codex session by Codex session ID, read-only by default."""
    return submit(prompt,workspace,write_access,resume_session=session_id)

@mcp.tool()
def codex_status(task_id: str) -> dict:
    """Get remote task status and associated Codex session ID."""
    return view(task_id)

@mcp.tool()
def codex_result(task_id: str) -> dict:
    """Read remote Codex task output, error, and session ID; 20K-character maximum."""
    return view(task_id, True)

@mcp.tool()
def codex_recent(limit: int = 10) -> dict:
    """List up to 20 recent task IDs, status and sessions (does not expose prompts)."""
    limit = min(20,max(1,limit))
    with lock, conn() as c:
        rows = c.execute("SELECT id,status,access,session_id,created_at FROM tasks ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall()
    return {"tasks":[dict(row) for row in rows]}

@mcp.tool()
def worker_submit(prompt: str, harness: str = "codex", workspace: str = ".", write_access: bool = False) -> dict:
    """Start an async devbox task with Codex (sandboxed shell) or OpenCode (text). Poll worker_result, answer worker_reply when input is required."""
    return submit(prompt, workspace, write_access, harness=harness, message_id=str(uuid.uuid4()))

@mcp.tool()
def worker_result(task_id: str) -> dict:
    """Read a delegated task's harness, status, question, error or final answer."""
    with conn() as c:
        row = c.execute("SELECT id,harness,context_id,status,output,error FROM tasks WHERE id=? AND a2a=1",(task_id,)).fetchone()
    return dict(row) if row else {"error":"Task not found"}

@mcp.tool()
def worker_reply(task_id: str, answer: str) -> dict:
    """Continue a task awaiting input on the same agent session."""
    return submit(answer, same_task=task_id, message_id=str(uuid.uuid4()))

from worker_protocol import install_routes
install_routes(mcp, submit, conn, ROOT)
from direct_relay import install_direct_relay
install_direct_relay(mcp, ROOT)

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
