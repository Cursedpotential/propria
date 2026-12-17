"""Shared Seafile transport for Studio and the file workers."""
import asyncio
import hashlib
import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from uuid import UUID

import httpx


class Library:
    def __init__(self, client, config, library):
        self.client = client
        self.library = str(UUID(library))
        self.directories = set()
        self._mkdir_lock = asyncio.Lock()
        self.base = config["base_url"].rstrip("/")
        self.headers = {"Authorization": "Token " + config["api_token"]}
        self.repo = f"/api2/repos/{UUID(library)}/"

    async def api(self, endpoint="", **params):
        response = await self.client.get(self.base + self.repo + endpoint,
                                         headers=self.headers, params=params)
        response.raise_for_status()
        return response.json()

    def transfer(self, link):
        parts = urlsplit(link)
        if not parts.path.startswith("/seafhttp/"):
            raise ValueError("Unexpected Seafile transfer path")
        return self.base + parts.path + ("?" + parts.query if parts.query else "")

    async def _parents(self, path):
        for parent in reversed(path.parents):
            if parent == PurePosixPath("/") or parent in self.directories:
                continue
            listing = await self.api("dir/", p=str(parent.parent))
            if not any(f["name"] == parent.name and f["type"] == "dir" for f in listing):
                result = await self.client.post(self.base + self.repo + "dir/", headers=self.headers,
                                                params={"p": str(parent)}, data={"operation": "mkdir"})
                result.raise_for_status()
            self.directories.add(parent)

    async def prepare(self, path):
        async with self._mkdir_lock:
            await self._parents(path)
        return any(f["name"] == path.name for f in await self.api("dir/", p=str(path.parent)))

    async def upload(self, path, source, size, *, replace=False):
        link = await self.api("upload-link/", p=str(path.parent))
        boundary = secrets.token_hex(24)
        start = (f'--{boundary}\r\nContent-Disposition: form-data; name="parent_dir"\r\n\r\n{path.parent}\r\n'
                 f'--{boundary}\r\nContent-Disposition: form-data; name="replace"\r\n\r\n{int(replace)}\r\n'
                 f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
                 'Content-Type: application/octet-stream\r\n\r\n').encode()
        end = f"\r\n--{boundary}--\r\n".encode()

        async def body():
            yield start
            async for part in source:
                yield part
            yield end

        response = await self.client.post(
            self.transfer(link), content=body(),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                     "Content-Length": str(len(start) + size + len(end))})
        if not response.is_success:
            raise ValueError(f"Upload returned {response.status_code}")

    @staticmethod
    def _path(value):
        raw = str(value)
        if (not raw.startswith("/") or any(p in ("", ".", "..") for p in raw[1:].split("/"))
                or any(c in raw for c in (chr(0), chr(10), chr(13), chr(34), chr(92)))):
            raise ValueError("Invalid vault file path")
        return PurePosixPath(raw)

    @asynccontextmanager
    async def read(self, path, commit, byte_range=None):
        """Read a committed file. Reject a full-body reply to a Range request."""
        if not commit:
            raise ValueError("An exact Seafile revision is required")
        link = await self.api("file/revision/", p=str(self._path(path)), commit_id=commit)
        headers = {"Range": byte_range} if byte_range is not None else {}
        async with self.client.stream("GET", self.transfer(link), headers=headers) as response:
            expected = 206 if byte_range is not None else 200
            if response.status_code != expected:
                raise ValueError(f"Revision read returned {response.status_code}, expected {expected}")
            yield response

    async def checksum(self, path, revision):
        digest, count = hashlib.sha256(), 0
        async with self.read(path, revision) as response:
            async for part in response.aiter_bytes():
                digest.update(part)
                count += len(part)
        return digest.hexdigest(), count

    async def publish(self, path, chunks, size, *, expected_commit):
        """Publish under the caller's exclusive Package operation and verify the result."""
        path = self._path(path)
        if not expected_commit or (await self.api())["head_commit_id"] != expected_commit:
            raise ValueError("Vault changed before publication")
        exists = await self.prepare(path)
        digest = hashlib.sha256()
        count = 0

        async def payload():
            nonlocal count
            async for part in chunks:
                count += len(part)
                digest.update(part)
                yield part
            if count != size:
                raise ValueError("Source length changed")

        await self.upload(path, payload(), size, replace=exists)
        commit = (await self.api())["head_commit_id"]
        checksum, length = await self.checksum(path, commit)
        if length != size or checksum != digest.hexdigest():
            raise ValueError("Vault readback does not match publication")
        return dict(path=str(path), library=self.library, commit=commit, sha256=checksum, size=length)


class VaultClient(Library):
    """Use the managed library configured on the file worker."""

    @classmethod
    @asynccontextmanager
    async def from_env(cls):
        config = json.loads(Path(os.environ["PROPRIA_SEAFILE_CONNECTION_FILE"]).read_text(encoding="utf8"))
        async with httpx.AsyncClient(timeout=None) as client:
            yield cls(client, config, config["library"])


async def copy_verified(library, store, src, target):
    """Reconcile an existing file or stream its pinned original and verify the revision."""
    digest = hashlib.sha256()
    count = 0

    async def chunks():
        nonlocal count
        async for part in store.stream(src["key"], version_id=src["version"]):
            count += len(part)
            digest.update(part)
            yield part

    if await library.prepare(target):
        async for _ in chunks():
            pass
    else:
        await library.upload(target, chunks(), src["size"])
    commit = (await library.api())["head_commit_id"]
    checksum, length = await library.checksum(target, commit)
    if (count != src["size"] or length != count or checksum != digest.hexdigest()
            or src.get("sha256") and checksum != src["sha256"]):
        raise ValueError("Source and destination verification failed")
    return dict(commit=commit, sha256=checksum, size=length)
