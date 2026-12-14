"""Native Surreal file access to the bucket of a committed Cell."""

from __future__ import annotations

import json
import re

from server.analysis.surreal_client import (
    AnalysisDBConfigError,
    AnalysisDBQueryError,
    load_analysis_db_config,
    query_sql_sync,
)


class CellBucketError(RuntimeError):
    """The Cell bucket on the analysis server could not be defined or accessed."""


class CellBucket:
    def __init__(self, cell_id: str, prefix: str):
        if not re.fullmatch(r"ctr_[0-9a-f]+", cell_id):
            raise CellBucketError("Invalid Cell bucket identifier")
        self.cell_id = cell_id
        self.prefix = prefix.rstrip("/") + "/"
        try:
            self._config = load_analysis_db_config()
        except AnalysisDBConfigError as exc:
            raise CellBucketError(f"Missing Platform API analysis database setting: {exc}") from exc

    def bucket_url(self, relative_key: str) -> str:
        return self._config.bucket_url(self.cell_id, relative_key)

    def query(self, statement: str):
        try:
            results = query_sql_sync(statement, config=self._config, timeout=60.0)
            (result,) = results
        except (AnalysisDBQueryError, ValueError) as exc:
            raise CellBucketError(f"Surreal Cell bucket request failed: {exc}") from exc
        return result

    def define(self):
        backend = json.dumps("global://" + self.prefix.rstrip("/"))
        self.query(f"DEFINE BUCKET IF NOT EXISTS {self.cell_id} BACKEND {backend};")

    def redefine(self):
        """Point the Cell's bucket at this prefix, replacing its earlier definition (a Cell whose home folder was
        named after it was created; ``server/api/cell_home.py``). Effects: one DEFINE BUCKET OVERWRITE."""
        backend = json.dumps("global://" + self.prefix.rstrip("/"))
        self.query(f"DEFINE BUCKET OVERWRITE {self.cell_id} BACKEND {backend};")

    def file(self, key: str) -> str:
        if not key.startswith(self.prefix):
            raise CellBucketError("Object key is outside the Cell home")
        relative = key[len(self.prefix):]
        if any(part in ("", ".", "..") for part in relative.split("/")):
            raise CellBucketError("Object key is invalid")
        return f'type::file("{self.cell_id}", {json.dumps("/" + relative)})'

    def head(self, key: str):
        return self.query(f"RETURN file::head({self.file(key)});")

    def put(self, bucket: str, key: str, body: bytes, content_type: str):
        file = self.file(key)
        self.query(f'RETURN file::put({file}, b"{body.hex()}", {{content_type: {json.dumps(content_type)}}});')
        head = self.head(key)
        if not head or head.get("size") != len(body):
            raise CellBucketError("Cell metadata readback did not match the written size")
        return head.get("etag")

    def delete(self, bucket: str, key: str):
        self.query(f"RETURN file::delete({self.file(key)});")


class DriveHomeWriter:
    """Write the existing Cell and Package sidecars to the configured primary Drive."""

    def put(self, bucket: str, key: str, body: bytes, content_type: str) -> str:
        return self._apply(bucket, key, body, content_type)

    def delete(self, bucket: str, key: str) -> None:
        self._apply(bucket, key)

    @staticmethod
    def _apply(bucket: str, key: str, body: bytes | None = None,
               content_type: str = "application/octet-stream") -> str | None:
        import asyncio

        import httpx
        from casebible_index.object_store import configured_credentials, open_object_store

        async def operation() -> str | None:
            async with httpx.AsyncClient(timeout=60) as client:
                store = open_object_store(configured_credentials("gdrive"), bucket, client)
                if body is None:
                    await store.delete_key(key)
                    return None
                return await store.put_bytes(key, body, content_type)

        return asyncio.run(operation())
