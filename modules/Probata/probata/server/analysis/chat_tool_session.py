"""Serve the three pinned extraction tools over one private JSON-lines pipe."""

from __future__ import annotations

import json
import os
import sys
from collections import OrderedDict
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from queue import Empty, SimpleQueue
from threading import BoundedSemaphore, Lock
from time import monotonic

if __name__ == "__main__":
    sys.stdout.flush()
    _protocol = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8")
    # Native libraries can write directly to this descriptor during import.
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())

from server.analysis import chat_claim_runs as claims
from server.analysis.chat_claim_snapshot import MAX_SNAPSHOT_BYTES, TTL_SECONDS, _client, cache_enabled

PARALLELISM = 5
MAX_LOCAL_RUNS = 5
READ = "read_chat_units"
OMISSIONS = "find_chat_omissions"
SAVE = "extract_approved_chat_claims"
TOOLS = {READ, OMISSIONS, SAVE}


class ChatToolSession:
    def __init__(self) -> None:
        self._lock = Lock()
        self._active: set[str] = set()
        self._progress: OrderedDict[str, tuple[float, bytes]] = OrderedDict()
        self._connections: SimpleQueue = SimpleQueue()

    @contextmanager
    def _connection(self) -> Iterator:
        # Each SDK socket is leased to one request at a time.
        try:
            handle, db = self._connections.get_nowait()
        except Empty:
            handle = claims.analysis_connection(worker=True)
            db = handle.__enter__()
        try:
            yield db
        except BaseException:
            handle.__exit__(*sys.exc_info())
            raise
        else:
            self._connections.put((handle, db))

    def close(self) -> None:
        while not self._connections.empty():
            handle, _ = self._connections.get_nowait()
            handle.__exit__(None, None, None)

    @staticmethod
    def _key(run_id: str) -> str:
        return f"probata:chat-extraction-progress:v1:{run_id}"

    def _load(self, run_id: str) -> dict:
        with self._lock:
            stored = self._progress.pop(run_id, None)
            if stored and stored[0] > monotonic():
                self._progress[run_id] = stored
                return json.loads(stored[1])
        if cache_enabled() and (payload := _client().get(self._key(run_id))):
            return json.loads(payload)
        return {}

    def _store(self, run_id: str, state: dict) -> None:
        payload = json.dumps(state, separators=(",", ":"), ensure_ascii=False).encode()
        if len(payload) > MAX_SNAPSHOT_BYTES:
            raise ValueError("Chat tool progress exceeds the cache limit")
        if cache_enabled():
            _client().set(self._key(run_id), payload, ex=TTL_SECONDS)
        with self._lock:
            self._progress[run_id] = (monotonic() + TTL_SECONDS, payload)
            self._progress.move_to_end(run_id)
            while len(self._progress) > MAX_LOCAL_RUNS:
                self._progress.popitem(last=False)

    def _clean(self, run_id: str) -> None:
        with self._lock:
            self._progress.pop(run_id, None)
        if cache_enabled():
            from redis.exceptions import RedisError

            try:
                _client().delete(self._key(run_id))
            except RedisError:
                # The committed save is authoritative and the checkpoint still expires.
                print("Chat tool checkpoint cleanup will rely on expiration", file=sys.stderr)

    def _read(self, params: dict, state: dict) -> None:
        opened = claims._window(params)
        pin = claims._fingerprint(opened)
        first = state.get(READ)
        if first is not None and first["pin"] != pin:
            raise ValueError("Chat window changed between passes")
        if params.get("pass_ids"):
            from server.analysis.chat_configured_passes import run_step

            steps = params["settings"]["passes"]
            if [step["id"] for step in steps] != params["pass_ids"]:
                raise ValueError("Configured pass selection changed")
            completed = [step["id"] for step in first["semantic"]["passes"]] if first else []
            if completed != params["pass_ids"][:len(completed)]:
                raise ValueError("Cached pass order changed")
            for step in steps[len(completed):]:
                first = run_step({**params, "pass_id": step["id"], READ: first}, opened, pin)
                state[READ] = first
                self._store(params["run_id"], state)
        elif first is None:
            state[READ] = claims.read_chat_units(params, opened=opened)
            self._store(params["run_id"], state)

    def _call(self, tool: str, params: dict) -> dict:
        run_id = params["run_id"]
        if tool == SAVE and params.get("recipe", claims.LEGACY) == claims.LEGACY:
            receipt = claims.extract_approved_chat_claims(params, connection=self._connection())
        else:
            claims.validate_window(params)
            state = self._load(run_id)
            if tool == READ or READ not in state:
                self._read(params, state)
            if tool == READ:
                return {"ok": True}
            # A killed worker can leave a partial configured read checkpoint.
            if params.get("pass_ids") and len(state[READ]["semantic"]["passes"]) != len(params["pass_ids"]):
                self._read(params, state)
            if OMISSIONS not in state:
                state[OMISSIONS] = claims.find_chat_omissions({**params, READ: state[READ]})
                self._store(run_id, state)
            elif tool == OMISSIONS:
                opened = claims._window(params)
                if state[READ]["pin"] != claims._fingerprint(opened):
                    raise ValueError("Chat window changed between passes")
            if tool == OMISSIONS:
                return {"ok": True}
            receipt = claims.extract_approved_chat_claims({**params, **state}, connection=self._connection())
        self._clean(run_id)
        return {key: value for key, value in receipt.items() if key != "pending"}

    def call(self, tool: str, params: dict) -> dict:
        if tool not in TOOLS or not isinstance(params.get("run_id"), str):
            raise ValueError("Invalid chat tool request")
        run_id = params["run_id"]
        with self._lock:
            if run_id in self._active:
                raise RuntimeError("Chat tool run already in progress")
            self._active.add(run_id)
        try:
            return self._call(tool, params)
        finally:
            with self._lock:
                self._active.remove(run_id)


def main(protocol) -> None:
    sys.stdin.reconfigure(encoding="utf-8")
    with protocol:
        session = ChatToolSession()
        write_lock = Lock()
        slots = BoundedSemaphore(PARALLELISM)

        def respond(line: str) -> None:
            request_id = ""
            try:
                request = json.loads(line)
                if not isinstance(request, dict) or not isinstance(request.get("id"), str):
                    raise ValueError("Invalid chat tool request")
                request_id = request["id"]
                if not isinstance(request.get("tool"), str) or not isinstance(request.get("params"), dict):
                    raise ValueError("Invalid chat tool request")
                result = session.call(request["tool"], request["params"])
                encoded = json.dumps({"id": request_id, "result": result, "error": ""}, ensure_ascii=False)
            except Exception as error:
                # Provider/SDK exceptions may contain text or credentials.
                print(f"Chat tool request failed ({type(error).__name__})", file=sys.stderr)
                encoded = json.dumps({"id": request_id, "result": {}, "error": "Chat tool request failed"})
            try:
                with write_lock:
                    protocol.write(encoded + "\n")
                    protocol.flush()
            finally:
                slots.release()

        try:
            with ThreadPoolExecutor(max_workers=PARALLELISM) as executor:
                for line in sys.stdin:
                    slots.acquire()
                    executor.submit(respond, line)
        finally:
            session.close()


if __name__ == "__main__":
    main(_protocol)
