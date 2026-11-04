"""Interchangeable storage connectors; never silently relocate or overwrite source data.

S3Storage works for AWS S3, R2, B2 S3-compatible endpoints, and other compatible stores.
Credentials come from the SDK's environment/profile chain, never stored in manifests.
"""
from __future__ import annotations

import contextlib
import os
from pathlib import Path
from typing import BinaryIO, Iterator, Protocol, runtime_checkable

from .models import ObjectInfo
from .paths import safe_key, sha256_stream


@runtime_checkable
class Storage(Protocol):
    """One source/destination bucket or root; paths are relative keys."""

    def list(self, prefix: str = "") -> Iterator[ObjectInfo]: ...
    def stat(self, key: str) -> ObjectInfo | None: ...
    def open(self, key: str) -> contextlib.AbstractContextManager[BinaryIO]: ...
    def write(self, key: str, body: BinaryIO, length: int) -> ObjectInfo: ...


class LocalStorage:
    """Safe local filesystem adapter with exclusive writes and no symlink traversal."""

    def __init__(self, root: str | Path, *, recursive: bool = True):
        """Open a read-only view of ``root``; ``recursive=False`` lists only the files directly in it."""
        self.root = Path(root).expanduser().resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Storage root must be a directory")
        self.recursive = recursive
        self.identity = self.root.as_uri() + ("" if recursive else "#top-level-files")

    def _path(self, key: str, *, writing: bool = False) -> Path:
        safe_key(key)
        path = self.root.joinpath(*key.split("/"))
        cursor = self.root
        for part in key.split("/"):
            cursor = cursor / part
            if cursor.is_symlink():
                raise ValueError("Symlink traversal prohibited: " + key)
        if not path.resolve(strict=False).is_relative_to(self.root):
            raise ValueError("Key escapes local root")
        return path

    def list(self, prefix: str = "") -> Iterator[ObjectInfo]:
        """Yield source occurrences; skip symlinks entirely rather than following them."""
        if prefix:
            safe_key(prefix)
        from concurrent.futures import ThreadPoolExecutor
        import stat as statmod

        def lstat(path: Path):
            try:
                return path, path.lstat()
            except OSError:
                return path, None

        # Each stat on the B2 FUSE mount is a round trip, so a folder's entries are statted in parallel.
        with ThreadPoolExecutor(max_workers=32) as pool:
            for directory, folders, files in os.walk(self.root, followlinks=False):
                base = Path(directory)
                if self.recursive:
                    kept = [p for p, st in pool.map(lstat, [base / f for f in folders])
                            if st is not None and not statmod.S_ISLNK(st.st_mode)]
                    folders[:] = sorted(p.name for p in kept)
                else:
                    folders[:] = []
                wanted = []
                for name in sorted(files):
                    rel = (base / name).relative_to(self.root).as_posix()
                    if not prefix or rel == prefix or rel.startswith(prefix.rstrip("/") + "/"):
                        wanted.append(base / name)
                for src, info in pool.map(lstat, wanted):
                    if info is None or statmod.S_ISLNK(info.st_mode):
                        continue
                    yield ObjectInfo(uri=src.as_uri(), key=src.relative_to(self.root).as_posix(), size=info.st_size,
                                     modified_at=str(info.st_mtime_ns))

    def stat(self, key: str) -> ObjectInfo | None:
        """Return observed metadata, not verified byte identity."""
        p = self._path(key)
        if not p.is_file():
            return None
        st = p.stat()
        return ObjectInfo(uri=p.as_uri(), key=key, size=st.st_size, modified_at=str(st.st_mtime_ns))

    @contextlib.contextmanager
    def open(self, key: str) -> Iterator[BinaryIO]:
        """Open one file for readonly streaming; reject local symlink paths."""
        with self._path(key).open("rb") as handle:
            yield handle

    def write(self, key: str, body: BinaryIO, length: int) -> ObjectInfo:
        """Create a new key exactly once, with fsync; never replace a preexisting file."""
        if length < 0:
            raise ValueError("Negative object size")
        path = self._path(key, writing=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._path(key, writing=True)  # recheck after creating parents
        copied = 0
        with path.open("xb") as sink:
            while chunk := body.read(min(4 * 1024 * 1024, max(1, length - copied))):
                copied += len(chunk)
                if copied > length:
                    raise ValueError("Source is larger than the declared length")
                sink.write(chunk)
            sink.flush()
            os.fsync(sink.fileno())
        if copied != length:
            raise IOError(f"Short input: expected {length}, got {copied}")
        return self.stat(key)  # type: ignore[return-value]

    def remove_verified(self, key: str, expected_sha256: str, *, explicit: bool = False) -> None:
        """Remove only with explicit authorization and a full matching source hash."""
        if not explicit:
            raise PermissionError("Source removal requires explicit authorization")
        with self.open(key) as reader:
            if sha256_stream(reader) != expected_sha256:
                raise ValueError("Source bytes changed; refusing removal")
        self._path(key).unlink()


class S3Storage:
    """S3-compatible adapter for AWS S3, R2, and B2 with a credential-chain client.

    put_object uses If-None-Match:* for destination protection; unsupported endpoints
    fail closed. Large server-side copies can use boto3 managed multipart transfer.
    """

    def __init__(self, *, bucket: str, endpoint_url: str | None = None,
                 region_name: str | None = None, profile: str | None = None,
                 prefix: str = "", client=None):
        if not bucket:
            raise ValueError("Bucket is required")
        self.bucket = bucket
        self.prefix = prefix.strip("/")
        if self.prefix:
            safe_key(self.prefix)
        self.endpoint_url = endpoint_url
        if client is None:
            try:
                import boto3
            except ImportError as exc:
                raise RuntimeError("Install container-studio-buildkit[s3]") from exc
            session = boto3.Session(profile_name=profile, region_name=region_name)
            client = session.client("s3", endpoint_url=endpoint_url)
        self.client = client
        self.identity = f"s3://{bucket}/{self.prefix}".rstrip("/")

    @classmethod
    def r2(cls, *, bucket: str, account_id: str, **kwargs) -> "S3Storage":
        """Use R2's S3 endpoint; environment or profile supplies credentials."""
        return cls(bucket=bucket, endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com", **kwargs)

    @classmethod
    def b2(cls, *, bucket: str, region: str, **kwargs) -> "S3Storage":
        """Use B2's S3 endpoint; never use a bucket key as an API credential."""
        return cls(bucket=bucket, endpoint_url=f"https://s3.{region}.backblazeb2.com", region_name=region, **kwargs)

    def _key(self, key: str) -> str:
        safe_key(key)
        return f"{self.prefix}/{key}" if self.prefix else key

    def list(self, prefix: str = "") -> Iterator[ObjectInfo]:
        """Page complete object listings; ETag is not represented as SHA-256."""
        if prefix:
            safe_key(prefix)
        full = self._key(prefix) if prefix else (self.prefix + "/" if self.prefix else "")
        paginator = self.client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket, Prefix=full):
            for item in page.get("Contents", []):
                full_key = item["Key"]
                key = full_key[len(self.prefix) + 1:] if self.prefix else full_key
                if not key or key.endswith("/"):
                    continue
                yield ObjectInfo(uri=f"s3://{self.bucket}/{full_key}", key=key,
                                 size=item["Size"], etag=item.get("ETag"),
                                 modified_at=str(item.get("LastModified") or ""))

    def stat(self, key: str) -> ObjectInfo | None:
        """Read exact object metadata, including version when supported by provider."""
        full_key = self._key(key)
        try:
            h = self.client.head_object(Bucket=self.bucket, Key=full_key)
        except Exception as exc:
            response = getattr(exc, "response", None)
            code = str((response or {}).get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                return None
            raise
        return ObjectInfo(uri=f"s3://{self.bucket}/{full_key}", key=key, size=h["ContentLength"],
                          etag=h.get("ETag"), version_id=h.get("VersionId"),
                          metadata=dict(h.get("Metadata") or {}))

    @contextlib.contextmanager
    def open(self, key: str) -> Iterator[BinaryIO]:
        """Stream one object and close HTTP resources after use."""
        stream = self.client.get_object(Bucket=self.bucket, Key=self._key(key))["Body"]
        try:
            yield stream
        finally:
            stream.close()

    def write(self, key: str, body: BinaryIO, length: int) -> ObjectInfo:
        """Write conditionally with no overwrite; fail if backend rejects conditional PUT."""
        if length < 0:
            raise ValueError("Negative object size")
        self.client.put_object(Bucket=self.bucket, Key=self._key(key), Body=body,
                               ContentLength=length, IfNoneMatch="*")
        info = self.stat(key)
        if info is None or info.size != length:
            raise IOError("Destination not visible with expected size")
        return info

    def copy_server_side(self, from_key: str, to_key: str, *, expected_version: str | None = None) -> ObjectInfo:
        """Copy within one bucket using provider-side multipart; destination must be absent.

        Some S3-compatible stores lack atomic destination preconditions on COPY.
        Caller must use unique staging keys; never use this to replace existing data.
        """
        if self.stat(to_key) is not None:
            raise FileExistsError("Destination already exists")
        try:
            from boto3.s3.transfer import TransferConfig
        except ImportError as exc:
            raise RuntimeError("Install container-studio-buildkit[s3]") from exc
        source = {"Bucket": self.bucket, "Key": self._key(from_key)}
        if expected_version:
            source["VersionId"] = expected_version
        self.client.copy(source, self.bucket, self._key(to_key), Config=TransferConfig())
        result = self.stat(to_key)
        if result is None:
            raise IOError("Server-side copy has no destination")
        return result

# Range-based ZIP inspection avoids downloading multi-GB archives to list headers.
import io
from collections import OrderedDict

class _S3Seekable(io.RawIOBase):
    """Read-only, bounded-memory S3 range reader suitable for zipfile.ZipFile.

    Every range fetched separately; EOF, retries and object identity are handled by
    the SDK. Cache at most eight chunks; ETag is NOT a verified SHA-256 digest.
    """
    def __init__(self, store: S3Storage, key: str, *, block_size: int=1024*1024):
        self.store=store
        self.key=key
        info=store.stat(key)
        if info is None: raise FileNotFoundError(key)
        self.length=info.size
        self.version_id=info.version_id
        self.etag=info.etag
        self.block_size=block_size
        self.pos=0
        self.cache: OrderedDict[int,bytes]=OrderedDict()
        super().__init__()

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self, offset, whence=io.SEEK_SET):
        if whence==io.SEEK_SET: new=offset
        elif whence==io.SEEK_CUR: new=self.pos+offset
        elif whence==io.SEEK_END: new=self.length+offset
        else: raise ValueError('Invalid whence')
        if new<0: raise ValueError('Negative seek')
        self.pos=new
        return self.pos

    def _block(self,index:int)->bytes:
        if index in self.cache:
            self.cache.move_to_end(index)
            return self.cache[index]
        start=index*self.block_size
        end=min(self.length,start+self.block_size)-1
        if start>=self.length: return b''
        kwargs={'Bucket':self.store.bucket,'Key':self.store._key(self.key),'Range':f'bytes={start}-{end}'}
        if self.version_id:kwargs['VersionId']=self.version_id
        elif self.etag:kwargs['IfMatch']=self.etag
        response=self.store.client.get_object(**kwargs)
        body=response['Body']
        try: data=body.read()
        finally: body.close()
        if len(data)!=end-start+1: raise IOError('Short S3 ranged read')
        self.cache[index]=data
        if len(self.cache)>8: self.cache.popitem(last=False)
        return data

    def read(self,size:int=-1)->bytes:
        if self.closed: raise ValueError('Closed reader')
        limit=max(0,self.length-self.pos)
        if size is None or size<0: size=limit
        size=min(size,limit)
        remaining=size
        out=[]
        while remaining:
            index=self.pos//self.block_size
            offset=self.pos%self.block_size
            piece=self._block(index)[offset:offset+remaining]
            if not piece: raise IOError('Unexpected end of ranged object')
            out.append(piece)
            self.pos+=len(piece)
            remaining-=len(piece)
        return b''.join(out)

@contextlib.contextmanager
def _open_s3_seekable(self:S3Storage, key:str):
    handle=_S3Seekable(self,key)
    try: yield handle
    finally: handle.close()

S3Storage.open_seekable = _open_s3_seekable
