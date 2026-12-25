"""Shared Seafile transport for Studio and the file workers."""
import asyncio
import hashlib
import json
import os
import re
import secrets
from collections import deque
from contextlib import aclosing, asynccontextmanager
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

    async def search(self, query: str, limit: int, *, names: bool):
        """Return search candidates from the configured Cell library."""
        if not query.strip() or len(query) > 4096 or not 1 <= limit <= 100:
            raise ValueError("Invalid library search")
        response = await self.client.get(
            self.base + "/api2/search/", headers=self.headers, timeout=8,
            params={"q": query, "search_repo": self.library, "per_page": limit,
                    "search_filename_only": "true" if names else "false"},
        )
        response.raise_for_status()
        page = response.json()
        files = []
        for hit in page["results"]:
            if hit.get("repo_id") != self.library or hit.get("is_dir"):
                continue
            path = str(self._path(hit["fullpath"]))
            files.append({"path": path, "size": hit.get("size")})
        return {"library": self.library, "files": files, "has_more": bool(page["has_more"])}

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
        return path.name in await self.directory_names(path)

    async def directory_names(self, path):
        async with self._mkdir_lock:
            await self._parents(path)
        return {f["name"] for f in await self.api("dir/", p=str(path.parent))}

    async def upload(self, path, source, size, *, replace=False):
        await self.upload_many([(path, source, size)], replace=replace)

    async def upload_many(self, files, *, replace=False):
        """Use one Seafile multipart request for files sharing a parent directory."""
        parent, = {path.parent for path, _, _ in files}
        if len({path.name for path, _, _ in files}) != len(files):
            raise ValueError("Duplicate upload target")
        link = await self.api("upload-link/", p=str(parent))
        boundary = secrets.token_hex(24)
        start = (f'--{boundary}\r\nContent-Disposition: form-data; name="parent_dir"\r\n\r\n{parent}\r\n'
                 f'--{boundary}\r\nContent-Disposition: form-data; name="replace"\r\n\r\n{int(replace)}\r\n').encode()
        headers = [(start if i == 0 else b"\r\n") +
                   (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
                    'Content-Type: application/octet-stream\r\n\r\n').encode()
                   for i, (path, _, _) in enumerate(files)]
        end = f"\r\n--{boundary}--\r\n".encode()

        async def body():
            # Send each separator together with its boundary. Older Seafile
            # multipart parsers can consume an isolated CRLF as file data.
            for header, (_, source, size) in zip(headers, files):
                yield header
                count = 0
                async for part in source:
                    count += len(part)
                    yield part
                if count != size:
                    raise ValueError("Upload source length mismatch")
            yield end

        length = len(end) + sum(len(h) + f[2] for h, f in zip(headers, files))
        response = await self.client.post(
            self.transfer(link), content=body(),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                     "Content-Length": str(length)})
        if not response.is_success:
            detail = response.text.strip() if len(response.content) <= 96 else ""
            known = ("Invalid argument replace.", "Parent dir doesn't exist.", "Invalid parent dir.",
                     "Upload offset is invalid.", "Invalid relative path.", "No file uploaded.",
                     "Bad request.", "Bad request", "Malformed multipart request.")
            cause = f" ({detail})" if detail in known else f" ({len(response.content)} response bytes)"
            raise ValueError(f"Upload returned {response.status_code}{cause}")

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

    async def _read_block(self, file_id, block_id, parent, limit):
        link = await self.api(f"files/{file_id}/blks/{block_id}/download-link/", p=parent)
        data = bytearray()
        async with self.client.stream("GET", self.transfer(link)) as response:
            if response.status_code != 200:
                raise ValueError(f"Vault block read returned {response.status_code}")
            async for piece in response.aiter_bytes():
                if len(data) + len(piece) > limit:
                    raise ValueError("Vault block exceeds the read budget")
                data.extend(piece)
        # Seafile uses SHA-1 for block identities. The caller also checks the
        # complete original against its independently recorded SHA-256.
        if not data or hashlib.sha1(data, usedforsecurity=False).hexdigest() != block_id:
            raise ValueError("Vault block identity mismatch")
        return data

    async def revision_blocks(self, path, commit, size, *, concurrency, limit):
        """Read a pinned XML in order without rescanning every preceding block."""
        path = self._path(path)
        if not commit or size <= 0 or concurrency < 1 or limit < 1:
            raise ValueError("Invalid vault revision or read budget")
        pin = await self.client.get(self.base + self.repo + "file/revision/", headers=self.headers,
                                    params={"p": str(path), "commit_id": commit})
        pin.raise_for_status()
        file_id = pin.headers.get("oid", "")
        index = await self.api("file/", p=str(path), op="downloadblks")
        ids = index.get("blklist")
        if (not re.fullmatch("[a-f0-9]{40}", file_id) or index.get("file_id") != file_id
                or index.get("encrypted") is not False or not isinstance(ids, list) or not ids
                or any(not re.fullmatch("[a-f0-9]{40}", block_id) for block_id in ids)):
            raise ValueError("Vault block list does not match the pinned revision")

        pending = deque()
        remaining = size
        blocks = iter(ids)
        try:
            while True:
                while len(pending) < concurrency:
                    block_id = next(blocks, None)
                    if block_id is None:
                        break
                    pending.append(asyncio.create_task(
                        self._read_block(file_id, block_id, str(path.parent), limit)))
                if not pending:
                    break
                buf = await pending.popleft()
                remaining -= len(buf)
                if remaining < 0:
                    raise ValueError("Oversized vault revision")
                yield buf
                del buf
            if remaining:
                raise ValueError("Short vault revision")
        finally:
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)

    async def checksum_blocks(self, path, revision, size, *, concurrency, limit):
        digest = hashlib.sha256()
        length = 0
        async with aclosing(self.revision_blocks(
            path, revision, size, concurrency=concurrency, limit=limit,
        )) as blocks:
            async for block in blocks:
                digest.update(block)
                length += len(block)
        return digest.hexdigest(), length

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


async def copy_verified(library, store, src, target, *, checksum_reader=None):
    """Reconcile an existing file or stream its pinned original and verify the revision."""
    digest = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False) if src.get("provider_md5") else None
    count = 0

    async def chunks():
        nonlocal count
        async for part in store.stream(src["key"], version_id=src["version"]):
            count += len(part)
            digest.update(part)
            if md5 is not None:
                md5.update(part)
            yield part

    if await library.prepare(target):
        async for _ in chunks():
            pass
    else:
        await library.upload(target, chunks(), src["size"])
    commit = (await library.api())["head_commit_id"]
    verify = checksum_reader or library.checksum
    checksum, length = await verify(target, commit)
    if (count != src["size"] or length != count or checksum != digest.hexdigest()
            or src.get("sha256") and checksum != src["sha256"]
            or md5 is not None and md5.hexdigest() != src["provider_md5"]):
        raise ValueError("Source and destination verification failed")
    return dict(commit=commit, sha256=checksum, size=length,
                **({"source_md5": md5.hexdigest()} if md5 is not None else {}))
