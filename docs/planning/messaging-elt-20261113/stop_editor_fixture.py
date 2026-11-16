"""Close only this task's devbox fixture API, Vite and browser processes.

Inputs: fixed isolated task root. Output: matched PIDs. Effects: SIGTERM for
verified task-owned processes only, never services or the host machine.
"""
import os
import signal
from pathlib import Path

ROOT = "/home/kasm-user/work/message-editor-01a1d85b"
matched = []
for item in Path("/proc").iterdir():
    if not item.name.isdigit() or int(item.name) == os.getpid():
        continue
    try:
        args = (item / "cmdline").read_bytes().split(b"\0")
        owned_browser = any(arg.startswith((ROOT + "/chrome-").encode()) for arg in args)
        owned_browser = owned_browser or any(
            arg.startswith(("--user-data-dir=" + ROOT + "/chrome-").encode()) for arg in args
        )
        owned_vite = b"vite.editor-fixture.config.ts" in args and os.readlink(item / "cwd") == (
            ROOT + "/modules/Probata/probata/modules/workbench/web"
        )
        owned_api = b"devbox_editor_fixture:app" in args and (
            "EDITOR_FIXTURE_ROOT=" + ROOT
        ).encode() in (item / "environ").read_bytes().split(b"\0")
        if owned_browser or owned_vite or owned_api:
            os.kill(int(item.name), signal.SIGTERM)
            matched.append(int(item.name))
    except (OSError, PermissionError, ProcessLookupError):
        continue
print({"terminated_task_fixture_pids": matched})
