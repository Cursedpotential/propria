#!/usr/bin/env python3
"""Supervise the restored loopback NIM relay inside the existing devbox."""
import signal
import subprocess
import time
from devbox_runtime import DOCKER, devbox

stopping = False

def stop_requested(*_):
    global stopping
    stopping = True

signal.signal(signal.SIGTERM, stop_requested)
signal.signal(signal.SIGINT, stop_requested)
box, _ = devbox()
bootstrap = """
import os,pathlib
os.umask(0o077)
p=pathlib.Path.home()/'.local/state/codex-nim-relay/server.pid'
p.parent.mkdir(parents=True,exist_ok=True)
p.write_text(str(os.getpid()))
exe='/home/kasm-user/.local/bin/codex-nim-relay'
os.execv(exe,[exe])
"""
cleanup = """
import os,pathlib,signal
p=pathlib.Path.home()/'.local/state/codex-nim-relay/server.pid'
try:
    pid=int(p.read_text().strip())
    proc=pathlib.Path('/proc')/str(pid)
    command=(proc/'cmdline').read_bytes()
    if proc.stat().st_uid==os.getuid() and (b'codex-relay-venv/bin/codex-relay' in command or b'.local/bin/codex-nim-relay' in command):
        os.kill(pid,signal.SIGTERM)
except (OSError,ValueError):
    pass
"""
child = subprocess.Popen([DOCKER, "exec", "-u", "kasm-user", box, "/usr/bin/python3", "-c", bootstrap])
try:
    while child.poll() is None and not stopping:
        time.sleep(0.25)
finally:
    if stopping:
        subprocess.run([DOCKER, "exec", "-u", "kasm-user", box, "/usr/bin/python3", "-c", cleanup], timeout=8, check=False)
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.terminate()
raise SystemExit(0 if stopping else child.returncode)
