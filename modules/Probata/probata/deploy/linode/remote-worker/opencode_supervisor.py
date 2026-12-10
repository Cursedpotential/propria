#!/usr/bin/env python3
"""Supervise the existing loopback-only OpenCode process in the selected devbox."""
import signal
import subprocess
import time
from devbox_runtime import DOCKER, devbox

STOP = False

def stop_requested(*_):
    global STOP
    STOP = True

signal.signal(signal.SIGTERM, stop_requested)
signal.signal(signal.SIGINT, stop_requested)
box, _ = devbox()
serve = "/home/kasm-user/.local/share/opencode-worker/serve"
child = subprocess.Popen([DOCKER, "exec", "-u", "kasm-user", box, serve])
cleanup = """
import pathlib,os,signal
p=pathlib.Path.home()/'.local/share/opencode-worker/server.pid'
try:
    pid=int(p.read_text().strip())
    command=pathlib.Path('/proc',str(pid),'cmdline').read_bytes().replace(b'\\0',b' ')
    if b'opencode' in command and b'serve' in command and b'4096' in command:
        os.kill(pid,signal.SIGTERM)
except (OSError,ValueError):
    pass
"""
try:
    while child.poll() is None and not STOP:
        time.sleep(0.25)
finally:
    if STOP:
        subprocess.run([DOCKER, "exec", "-u", "kasm-user", box, "/usr/bin/python3", "-c", cleanup],
                       timeout=8, check=False)
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.terminate()
raise SystemExit(0 if STOP else child.returncode)
