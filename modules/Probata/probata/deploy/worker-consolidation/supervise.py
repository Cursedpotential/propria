"""Supervise compatible, unchanged Temporal runtimes in one container.

Inputs: a private manifest containing each original command, directory and environment.
Outputs: child process status and inherited logs. Effects: starts those two processes,
forwards shutdown signals, and exits on either child failure. Choose for same-runtime
consolidation while preserving separate process environments and Activity registrations.
Byline: Codex, GPT-6, 2026-10-20.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request

STATUS = Path('/tmp/worker-supervisor-status.json')


def health(status: Path = STATUS) -> bool:
    """Check both child processes and the API; input status path, output readiness, no writes."""
    try:
        state = json.loads(status.read_text())
        for item in state['children']:
            os.kill(item['pid'], 0)
            proc = Path('/proc') / str(item['pid']) / 'stat'
            if proc.exists() and proc.read_text().split(') ', 1)[1].startswith('Z'):
                return False
        if state.get('health_url'):
            with urllib.request.urlopen(state['health_url'], timeout=5) as response:
                return response.status == 200 and len(state['children']) == state['expected_children']
        return len(state['children']) == state['expected_children']
    except (OSError, ValueError, KeyError):
        return False


def supervise(manifest: dict, status: Path = STATUS) -> int:
    """Run preserved API/worker commands; stop both on failure or signal and return an exit code.

    Inputs: two-role process manifest and status path. Outputs: process exit code.
    Effects: starts child groups with independent environments, handles SIGTERM/SIGINT,
    gives the Temporal child SIGINT to unwind asyncio, and waits within the stop budget.
    """
    specs = manifest['processes']
    if len(specs) < 2 or len({s['role'] for s in specs}) != len(specs):
        raise ValueError('At least two uniquely named processes are required')
    stopping = False
    children: list[tuple[dict, subprocess.Popen]] = []

    def request_stop(signum: int, frame: object) -> None:
        """Record container shutdown; inputs signal/frame, no child I/O inside the handler."""
        nonlocal stopping
        stopping = True

    old_handlers = {s: signal.signal(s, request_stop) for s in (signal.SIGTERM, signal.SIGINT)}
    result = 0
    try:
        for spec in specs:
            if stopping:
                break
            child = subprocess.Popen(spec['command'], cwd=spec['cwd'], env=spec['environment'],
                                     start_new_session=True)
            children.append((spec, child))
            print(f"started {spec['role']} pid={child.pid}", flush=True)
        status.write_text(json.dumps({'expected_children': len(specs),
                                      'health_url': manifest.get('health_url'),
                                      'children': [{'role': spec['role'], 'pid': child.pid}
                                                   for spec, child in children]}))
        while not stopping:
            for spec, child in children:
                code = child.poll()
                if code is not None:
                    print(f"{spec['role']} exited code={code}; stopping companion", flush=True)
                    result = code if code > 0 else 1
                    stopping = True
                    break
            if not stopping:
                time.sleep(0.2)
    finally:
        for spec, child in children:
            if child.poll() is None:
                try:
                    os.killpg(child.pid, signal.SIGTERM if spec['role'] == 'api' else signal.SIGINT)
                except ProcessLookupError:
                    pass
        deadline = time.monotonic() + float(manifest.get('shutdown_seconds', 270))
        for spec, child in children:
            if child.poll() is None:
                try:
                    child.wait(timeout=max(0.1, deadline-time.monotonic()))
                except subprocess.TimeoutExpired:
                    print(f"{spec['role']} exceeded shutdown budget", flush=True)
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
                    result = 1
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)
    return result


def main() -> int:
    """Read a private runtime manifest or check readiness; input CLI flags, output exit status."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', default='/run/worker-processes/manifest.json')
    parser.add_argument('--health', action='store_true')
    args = parser.parse_args()
    if args.health:
        return 0 if health() else 1
    return supervise(json.loads(Path(args.manifest).read_text()))


if __name__ == '__main__':
    sys.exit(main())
