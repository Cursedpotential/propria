"""Shared fixtures for container tests: an S3-compatible bucket served over httpx, and real
embedded SurrealDB.

The bucket stands in for Backblaze B2 only (no B2 is reachable from a test run). It speaks the
subset Intake uses: ListObjectVersions with delimiter and markers, HEAD/GET with Range and
versionId, PUT with version IDs, and ?object-lock. The catalog is never faked: tests use an
embedded SurrealDB (``mem://``) through the same ContextStore the service uses.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from contextlib import asynccontextmanager
from types import SimpleNamespace
from urllib.parse import parse_qs, unquote
from xml.sax.saxutils import escape

import httpx

ACTOR, MATTER = "subject_test", "matter-1"
BUCKET = "salem-data"
PREFIX = "consignatio/casevault/"
CREDENTIALS_DOC = {
    "access_key_id": "0045fakekeyid0000000007",
    "secret_access_key": "fake-secret-value",
    "endpoint_url": "https://s3.us-west-004.example.com",
    "region": "us-west-004",
}


class FakeBucket:
    """A versioned bucket. Objects are stored by full key as a list of versions, newest last."""

    def __init__(self, lock_enabled: bool = False) -> None:
        self.objects: dict[str, list[dict]] = {}
        self.lock_enabled = lock_enabled
        self.requests: list[tuple[str, str]] = []
        self.puts: list[dict] = []
        self._counter = 0

    def put(self, key: str, data: bytes, meta: dict | None = None) -> str:
        """Add a new version of ``key`` and return its version ID."""
        self._counter += 1
        version = f"v{self._counter:04d}"
        self.objects.setdefault(key, []).append(
            {
                "version": version,
                "data": data,
                "meta": meta or {},
                "modified": "2026-10-31T00:00:00.000Z",
            }
        )
        return version

    def remove(self, key: str) -> str:
        """Remove ``key`` as a versioned bucket does: add a delete marker, keep every version."""
        self._counter += 1
        version = f"d{self._counter:04d}"
        self.objects.setdefault(key, []).append(
            {
                "version": version,
                "data": b"",
                "meta": {},
                "modified": "2026-10-31T00:00:00.000Z",
                "marker": True,
            }
        )
        return version

    def latest(self, key: str) -> dict | None:
        """Return the newest version record of a key, or None when it is absent or deleted."""
        versions = self.objects.get(key)
        if not versions or versions[-1].get("marker"):
            return None
        return versions[-1]

    def find(self, key: str, version: str | None) -> dict | None:
        """Return a specific version, or the newest when none is named."""
        if not version:
            return self.latest(key)
        return next(
            (
                v
                for v in self.objects.get(key, [])
                if v["version"] == version and not v.get("marker")
            ),
            None,
        )

    def handle(self, request: httpx.Request) -> httpx.Response:
        """Serve one signed S3 request."""
        assert request.headers["authorization"].startswith("AWS4-HMAC-SHA256 Credential=")
        path = unquote(request.url.path)
        query = {
            k: v[0] for k, v in parse_qs(request.url.query.decode(), keep_blank_values=True).items()
        }
        _, _, rest = path.lstrip("/").partition("/")
        self.requests.append((request.method, rest or "<bucket>"))
        if not rest:
            return self._bucket(query)
        version = query.get("versionId")
        if request.method == "PUT":
            body = request.content
            assert request.headers["x-amz-content-sha256"] == hashlib.sha256(body).hexdigest()
            meta = {
                k[len("x-amz-meta-") :]: v
                for k, v in request.headers.items()
                if k.startswith("x-amz-meta-")
            }
            new = self.put(rest, body, meta)
            self.puts.append({"key": rest, "version": new, "meta": meta})
            return httpx.Response(200, headers={"x-amz-version-id": new})
        record = self.find(rest, version)
        if record is None:
            return httpx.Response(404, content=b"<Error><Code>NoSuchKey</Code></Error>")
        data = record["data"]
        headers = {
            "content-length": str(len(data)),
            "last-modified": record["modified"],
            "etag": f'"{hashlib.md5(data).hexdigest()}"',
            "x-amz-version-id": record["version"],
            **{f"x-amz-meta-{k}": v for k, v in record["meta"].items()},
        }
        if request.method == "HEAD":
            return httpx.Response(200, headers=headers)
        span = request.headers.get("range")
        if span:
            start, _, end = span.removeprefix("bytes=").partition("-")
            data = data[int(start) : int(end) + 1]
            return httpx.Response(
                206, content=data, headers={**headers, "content-length": str(len(data))}
            )
        return httpx.Response(200, content=data, headers=headers)

    def _bucket(self, query: dict[str, str]) -> httpx.Response:
        if "object-lock" in query:
            if not self.lock_enabled:
                return httpx.Response(
                    404, content=b"<Error><Code>ObjectLockConfigurationNotFoundError</Code></Error>"
                )
            return httpx.Response(
                200,
                content=b"<ObjectLockConfiguration><ObjectLockEnabled>Enabled</ObjectLockEnabled>"
                b"<Rule><DefaultRetention><Mode>GOVERNANCE</Mode></DefaultRetention></Rule></ObjectLockConfiguration>",  # noqa: E501
            )
        prefix, delimiter = query.get("prefix", ""), query.get("delimiter", "")
        limit, marker = int(query.get("max-keys", "1000")), query.get("key-marker", "")
        items: list[tuple[str, str, dict | None]] = []
        seen_prefixes: set[str] = set()
        for key in sorted(self.objects):
            if not key.startswith(prefix):
                continue
            tail = key[len(prefix) :]
            if delimiter and delimiter in tail:
                common = prefix + tail.split(delimiter, 1)[0] + delimiter
                if common not in seen_prefixes:
                    seen_prefixes.add(common)
                    items.append((common, "prefix", None))
                continue
            for record in reversed(self.objects[key]):
                items.append((key, "version", record))
        page = [i for i in items if i[0] > marker][:limit]
        truncated = len([i for i in items if i[0] > marker]) > limit
        xml = ['<ListVersionsResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">']
        for name, kind, record in page:
            if kind == "prefix":
                xml.append(f"<CommonPrefixes><Prefix>{escape(name)}</Prefix></CommonPrefixes>")
            elif record.get("marker"):
                latest = self.objects[name][-1] is record
                xml.append(
                    f"<DeleteMarker><Key>{escape(name)}</Key><VersionId>{record['version']}</VersionId>"  # noqa: E501
                    f"<IsLatest>{str(latest).lower()}</IsLatest>"
                    f"<LastModified>{record['modified']}</LastModified></DeleteMarker>"
                )
            else:
                latest = self.objects[name][-1] is record
                xml.append(
                    f"<Version><Key>{escape(name)}</Key><VersionId>{record['version']}</VersionId>"
                    f"<IsLatest>{str(latest).lower()}</IsLatest><LastModified>{record['modified']}</LastModified>"  # noqa: E501
                    f"<ETag>&quot;{hashlib.md5(record['data']).hexdigest()}&quot;</ETag>"
                    f"<Size>{len(record['data'])}</Size></Version>"
                )
        xml.append(f"<IsTruncated>{str(truncated).lower()}</IsTruncated>")
        if truncated:
            xml.append(
                f"<NextKeyMarker>{escape(page[-1][0])}</NextKeyMarker><NextVersionIdMarker>x</NextVersionIdMarker>"  # noqa: E501
            )
        xml.append("</ListVersionsResult>")
        return httpx.Response(200, content="".join(xml).encode())


def install_bucket(monkeypatch, tmp_path, bucket: FakeBucket, *, write: bool = False) -> None:
    """Point Intake's object store and httpx clients at the fake bucket for one test."""
    credentials = tmp_path / "b2.json"
    credentials.write_text(json.dumps(CREDENTIALS_DOC))
    monkeypatch.setenv("INTAKE_OBJECT_STORE_CREDENTIALS", str(credentials))
    # The fixtures live under PREFIX; pin that root (the production default is the bucket root).
    monkeypatch.setenv(
        "SOURCE_ROOTS_JSON",
        json.dumps([{"id": "b2-vault", "label": "B2 / Casevault", "url": f"b2://salem-data/{PREFIX}"}]),
    )
    if write:
        monkeypatch.setenv("INTAKE_MANIFEST_WRITE_CREDENTIALS", str(credentials))
    else:
        monkeypatch.delenv("INTAKE_MANIFEST_WRITE_CREDENTIALS", raising=False)
    real_async, real_sync = httpx.AsyncClient, httpx.Client

    def make_async(*args, **kwargs):
        kwargs.setdefault("transport", httpx.MockTransport(bucket.handle))
        return real_async(*args, **kwargs)

    def make_sync(*args, **kwargs):
        kwargs.setdefault("transport", httpx.MockTransport(bucket.handle))
        return real_sync(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", make_async)
    monkeypatch.setattr(httpx, "Client", make_sync)


def binding_for(actor: str = "subject_test") -> SimpleNamespace:
    """A workspace binding with the fields graph_session reads."""
    return SimpleNamespace(
        actor=actor, endpoint="mem://", namespace="intake", database="workspaces"
    )


@asynccontextmanager
async def embedded_store():
    """Yield a ContextStore over a fresh embedded SurrealDB (real queries, no persistence)."""
    from surrealdb import AsyncSurreal

    from casebible_index.context import ContextStore

    async with AsyncSurreal("mem://") as db:
        await db.use("intake", "workspaces")
        store = ContextStore(db)
        # The once-per-process schema DDL that graph_session runs on first use.
        from casebible_index.investigation.container_catalog import ensure_schema

        await ensure_schema(store)
        await store._query("DEFINE TABLE IF NOT EXISTS context_stream_receipt SCHEMALESS;")
        yield store


def patch_sessions(monkeypatch, store, actor: str = "subject_test") -> None:
    """Make every ``graph_session(subject)`` in the container modules yield the embedded store."""

    @asynccontextmanager
    async def session(subject: str):
        yield store, None, binding_for(actor)

    for module in ("container_activities", "container_api"):
        monkeypatch.setattr(f"casebible_index.investigation.{module}.graph_session", session)


def make_zip(files: dict[str, bytes]) -> bytes:
    """Build a zip in memory."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


def command(path: str = "Exports/FB", kind: str = "folder", **extra) -> dict:
    """A ContainerWorkflow command as the API builds it."""
    base = path.removesuffix(".zip")
    return {
        "kind": "container",
        "mode": "LIVE",
        "subject": "owner",
        "matter_id": MATTER,
        "request_key": "k1",
        "container_id": "c-fb",
        "root": "b2-vault",
        "path": path,
        "base": base,
        "path_kind": kind,
        "label": "FB export",
        **extra,
    }


async def mark(cmd: dict, when: str = "2026-10-31T10:00:00Z") -> dict:
    """Run the four container steps in order, as ContainerWorkflow does, and return every result."""
    from casebible_index.investigation import container_activities as act

    pinned = await act.container_members_activity({"command": cmd})
    inventory = await act.archive_inventory_activity({"command": cmd, "members": pinned})
    base = {"command": cmd, "members": pinned, "inventory": inventory, "marked_at": when}
    manifest = await act.write_manifest_activity(base)
    done = await act.mark_container_activity({**base, "manifest": manifest, "workflow_id": "wf"})
    return {"pinned": pinned, "inventory": inventory, "manifest": manifest, "done": done}
