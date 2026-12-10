"""Locate the current Coolify devbox and run OpenCode's private API in its namespace."""
import json
import os
import subprocess

DOCKER = "/usr/bin/docker"
MODEL = "reasoning/openrouter-free/nvidia/nemotron-3-ultra-550b-a55b:free"
FILTERS = [
    "--filter", "label=com.docker.compose.project=" + os.environ.get("DEVBOX_COMPOSE_PROJECT", "pd3xc78ahqkfswq12bpfqgy1"),
    "--filter", "label=com.docker.compose.service=devbox",
]

def devbox():
    result = subprocess.run([DOCKER, "ps", *FILTERS, "--format", "{{.ID}} {{.Names}}"],
                            text=True, capture_output=True, timeout=10, check=True)
    rows = result.stdout.splitlines()
    if len(rows) != 1:
        raise RuntimeError(f"Expected one running Coolify devbox, found {len(rows)}")
    return rows[0].split(" ", 1)

# Run inside the devbox so the native server can stay on loopback. Credentials never leave it.
OPENCODE_CLIENT = """
import sys,json,base64,urllib.request,urllib.parse,urllib.error,pathlib
data=json.load(sys.stdin)
workspace=pathlib.Path(data['workspace'])
home=pathlib.Path.home()
root=workspace.resolve(strict=True)
relative=root.relative_to(home)
if (workspace!=root or not root.is_dir() or not relative.parts or
    relative.parts==('desktop',) or any(x.startswith('.') and x!='.worktrees' for x in relative.parts)):
    raise SystemExit('Select a project workspace or the default sandbox')
key=(pathlib.Path.home()/'.local/share/opencode-worker/server-password').read_text().strip()
headers={'Authorization':'Basic '+base64.b64encode(('opencode:'+key).encode()).decode(),'Content-Type':'application/json'}
url='http://127.0.0.1:4096'+data['path']+'?'+urllib.parse.urlencode({'directory':data['workspace']})
req=urllib.request.Request(url,data=json.dumps(data['body']).encode(),headers=headers,method='POST')
try:
    with urllib.request.urlopen(req,timeout=310) as r: print(json.dumps(json.load(r)))
except urllib.error.HTTPError as e:
    raise SystemExit(f'OpenCode returned HTTP {e.code}')
"""

def open_request(box, path, body, workspace):
    proc = subprocess.run([DOCKER, "exec", "-i", "-u", "kasm-user", box, "/usr/bin/python3", "-c", OPENCODE_CLIENT],
                          input=json.dumps({"path": path,"body": body,"workspace":workspace}),
                          capture_output=True, text=True, timeout=330)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip()[-500:] or "OpenCode request failed")
    return json.loads(proc.stdout)

def opencode_run(box, workspace, prompt, session):
    if not session:
        session = open_request(box, "/session", {"title":"Remote delegation"}, workspace)["id"]
    result = open_request(box, f"/session/{session}/message", {
        "agent":"delegate",
        "parts":[{"type":"text","text":prompt}],
    }, workspace)
    if result.get("info", {}).get("error"):
        err = result["info"]["error"]
        raise RuntimeError(f"OpenCode turn failed: {err.get('name','provider error')}")
    answer = "\n".join(x["text"] for x in result.get("parts", []) if x.get("type")=="text")
    if not answer.strip():
        raise RuntimeError("OpenCode returned no answer")
    return session, answer
