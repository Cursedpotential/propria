"""Native Surreal file access to the B2-backed bucket of a committed Cell."""

from __future__ import annotations

import json
import os
import re
from urllib.parse import urlsplit, urlunsplit

import httpx


class CellBucketError(RuntimeError):
    """The Cell bucket on the analysis server could not be defined or accessed."""


class CellBucket:
    def __init__(self, cell_id: str, prefix: str):
        if not re.fullmatch(r"ctr_[0-9a-f]+", cell_id):
            raise CellBucketError("Invalid Cell bucket identifier")
        self.cell_id = cell_id
        self.prefix = prefix.rstrip("/") + "/"
        try:
            parts = urlsplit(os.environ["SURREAL_ANALYSIS_URL"])
            namespace = os.environ["SURREAL_ANALYSIS_NS"]
            database = os.environ["SURREAL_ANALYSIS_DB"]
        except KeyError as exc:
            raise CellBucketError(f"Missing Platform API analysis database setting {exc.args[0]}") from exc
        scheme = {"ws": "http", "wss": "https"}.get(parts.scheme, parts.scheme)
        self.url = urlunsplit((scheme, parts.netloc, "/sql", "", ""))
        self.headers = {"Accept": "application/json", "Surreal-NS": namespace, "Surreal-DB": database}

    def query(self, statement: str):
        user = os.environ.get("SURREAL_ANALYSIS_USER")
        password = os.environ.get("SURREAL_ANALYSIS_PASSWORD")
        if not user or not password:
            raise CellBucketError("The Platform API's Surreal root credentials are unavailable")
        try:
            response = httpx.post(self.url, content=statement, headers=self.headers, auth=(user, password), timeout=60)
            response.raise_for_status()
            result, = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise CellBucketError("Surreal Cell bucket request failed") from exc
        if result.get("status") != "OK":
            raise CellBucketError(str(result.get("result")))
        return result.get("result")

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
