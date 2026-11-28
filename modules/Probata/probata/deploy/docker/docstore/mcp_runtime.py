"""Supervise the existing Docstore and MemSearch MCP servers in one container."""

import asyncio
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys


MEMSEARCH_ROOT = Path("/opt/memsearch-root")
MEMSEARCH_ENV_PREFIX = "RUNTIME_MEMSEARCH_"
MEMSEARCH_ENV_KEYS = (
    "MEMSEARCH_MILVUS_URI",
    "MEMSEARCH_MILVUS_TOKEN",
    "MEMSEARCH_COLLECTION",
    "MEMSEARCH_EMBED_PROVIDER",
    "MEMSEARCH_EMBED_MODEL",
    "MEMSEARCH_EMBED_INPUT_TYPE",
    "MEMSEARCH_EMBED_BASE_URL",
    "NVIDIA_NIM_API_KEY",
)


def memsearch_environment():
    config = {}
    for key in MEMSEARCH_ENV_KEYS:
        value = os.environ.get(MEMSEARCH_ENV_PREFIX + key)
        if value:
            config[key] = value
    return {
        "HOME": "/tmp",
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "PYTHONUNBUFFERED": "1",
        "PYTHONUTF8": "1",
        "MCP_TRANSPORT": "http",
        "MCP_HOST": "0.0.0.0",
        "MCP_PORT": "8476",
        **config,
    }


def isolate_memsearch():
    """Use the original image filesystem without granting access to Docstore mounts."""
    os.chroot(MEMSEARCH_ROOT)
    os.chdir("/app")
    os.setgroups([])
    os.setgid(65534)
    os.setuid(65534)


async def main():
    memsearch_env = memsearch_environment()
    docstore_env = {key: value for key, value in os.environ.items()
                    if not key.startswith(MEMSEARCH_ENV_PREFIX)}
    # Docker provides current resolver and host settings to the shared container.
    for name in ("resolv.conf", "hosts"):
        target = MEMSEARCH_ROOT / "etc" / name
        target.unlink(missing_ok=True)
        shutil.copyfile(Path("/etc") / name, target)

    stopping = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signum, stopping.set)

    children = {}
    watchers = {}
    try:
        children["docstore"] = subprocess.Popen(
            [sys.executable, "/app/plugins/docstore/control/hosted.py"], env=docstore_env
        )
        children["memsearch"] = subprocess.Popen(
            ["/app/.venv/bin/python", "server.py"],
            env=memsearch_env,
            preexec_fn=isolate_memsearch,
        )
        for name, child in children.items():
            watchers[asyncio.create_task(asyncio.to_thread(child.wait))] = name
        shutdown = asyncio.create_task(stopping.wait())
        completed, _ = await asyncio.wait([shutdown, *watchers], return_when=asyncio.FIRST_COMPLETED)
        if stopping.is_set():
            return 0
        for task in completed:
            print(f"{watchers[task]} MCP exited with {task.result()}", file=sys.stderr)
        return 1
    finally:
        for child in children.values():
            if child.poll() is None:
                child.terminate()
        try:
            await asyncio.wait_for(asyncio.gather(*watchers), timeout=15)
        except TimeoutError:
            for child in children.values():
                if child.poll() is None:
                    child.kill()
        for child in children.values():
            await asyncio.to_thread(child.wait)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
