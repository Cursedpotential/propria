"""Locate the current Coolify devbox and run OpenCode's private API in its namespace."""
import json
import os
import subprocess
DOCKER = "/usr/bin/docker"
MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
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
# Run inside the devbox so the server credential stays in its namespace.
OPENCODE_CLIENT = """
import json, os, pathlib, subprocess, sys
data = json.load(sys.stdin)
home = pathlib.Path.home()
workspace = pathlib.Path(data["workspace"])
root = workspace.resolve(strict=True)
relative = root.relative_to(home)
if (workspace != root or not root.is_dir() or not relative.parts or
    relative.parts == ("desktop",) or any(x.startswith(".") and x != ".worktrees" for x in relative.parts)):
    raise SystemExit("Select a project workspace or the default sandbox")

worker = home / ".local/share/opencode-worker"
env = dict(os.environ, OPENCODE_PASSWORD=(worker / "server-password").read_text().strip())
command = [str(worker / "releases/2.4.5/opencode"), "--server", "http://127.0.0.1:4096",
           "run", "--agent", "delegate", "--format", "json"]
if data["session"]:
    command += ["--session", data["session"]]
else:
    command += ["--title", "Remote delegation"]
try:
    result = subprocess.run(command, cwd=root, env=env, input=data["prompt"], text=True,
                            capture_output=True, timeout=310)
except subprocess.TimeoutExpired:
    raise SystemExit("OpenCode turn timed out")
if result.returncode:
    raise SystemExit(f"OpenCode exited with status {result.returncode}")
session = None
reply = []
for line in result.stdout.splitlines():
    event = json.loads(line)
    if event["type"] == "error":
        raise SystemExit("OpenCode returned a turn error")
    session = event.get("sessionID") or session
    if event["type"] == "text":
        reply.append(event["part"]["text"])
if not session or (data["session"] and session != data["session"]):
    raise SystemExit("OpenCode returned an unexpected session")
if not any(part.strip() for part in reply):
    raise SystemExit("OpenCode returned no answer")
print(json.dumps({"session": session, "reply": reply}))
"""

def opencode_run(box, workspace, prompt, session):
    result = subprocess.run([DOCKER, "exec", "-i", "-u", "kasm-user", box, "/usr/bin/python3", "-c", OPENCODE_CLIENT],
                            input=json.dumps({"workspace": workspace, "prompt": prompt, "session": session}),
                            capture_output=True, text=True, timeout=330)
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[-500:] or "OpenCode request failed")
    event = json.loads(result.stdout)
    return event["session"], "\n".join(event["reply"])
