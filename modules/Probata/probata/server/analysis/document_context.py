"""Retain and project UTF-8 documents through six reference-only context stages.

Inputs: document-context-v1 source and stage references. Outputs: bounded receipts.
Effects: retained files, NIM calls and existing document collection writes. Choose
for narratives and documents; AI conversation decoding remains a separate lane.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from server.analysis.ai_context import ContextInvalid, ContextSearchStore, _bound

VERSION = "document-context-v1"
MAX_SOURCE_BYTES = 33554432
MAX_TEXT_BYTES = 2097152
MAX_CHUNKS = 256
MAX_BUNDLE_BYTES = 33554432


def identity(params):
    """Validate document identity; inputs are source coordinates, output is stable metadata, with no I/O."""
    if params.get("contract_version") != VERSION:
        raise ContextInvalid("contract_version must be document-context-v1")
    ref = params.get("source_ref")
    if not isinstance(ref, str) or len(ref) > 4096:
        raise ContextInvalid("source_ref must be bounded")
    uri = urlsplit(ref)
    if (
        uri.scheme not in {"file", "r2", "b2"}
        or not uri.path
        or uri.query
        or uri.fragment
        or (uri.scheme == "file" and uri.netloc)
        or (uri.scheme != "file" and not uri.netloc)
    ):
        raise ContextInvalid("source_ref must be an exact configured source URI")
    if params.get("source_kind") not in {"narrative", "document", "ai_derived_document"} or params.get(
        "source_format"
    ) not in {"plain_text", "markdown"}:
        raise ContextInvalid("unsupported document kind or format")
    attribution = params.get("attribution") or "unspecified"
    if attribution not in {"unspecified", "owner_account", "ai_derived", "mixed"}:
        raise ContextInvalid("unsupported attribution")
    source = {
        key: params.get(key)
        for key in ("source_ref", "provider_version_id", "source_version_id", "source_kind", "source_format", "title")
    }
    source["attribution"] = attribution
    expected = params.get("source_sha256") or ""
    if not isinstance(expected, str) or (expected and not re.fullmatch(r"[0-9a-fA-F]{64}", expected)):
        raise ContextInvalid("optional source_sha256 must be a SHA-256 digest")
    source["source_sha256"] = expected.lower()
    for key, value in source.items():
        if value is not None and (not isinstance(value, str) or len(value) > 4096):
            raise ContextInvalid(f"{key} must be bounded text")
    try:
        if not source["source_version_id"] or UUID(source["source_version_id"]).int == 0:
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise ContextInvalid("source_version_id must be a nonzero UUID") from None
    return source


def _root():
    """Resolve existing derived storage; inputs are environment, output is a path, with no writes."""
    root = Path(
        os.environ.get("DOCUMENT_CONTEXT_ROOT")
        or os.environ.get("AI_CONTEXT_ROOT", "/data/proffer/derive-scratch/ai-context")
    )
    if not root.is_absolute() or root.is_symlink():
        raise ContextInvalid("document context root must be absolute and non-symlink")
    return root.resolve()


def _chunker_id():
    """Identify the exact document partition configuration; output version text, effects package metadata read only."""
    from server.context_chunks.chunker import chunker_version

    return (
        f"{VERSION}|neural_text_spans|{chunker_version('neural_distilbert', overlap=0)}"
        "|document_maxchars=7000|offset=unicode_codepoint"
    )


def _path(params, stage):
    """Locate generation storage from source, request and chunker config; output path, no source or model I/O."""
    request_id = params.get("request_id")
    if not isinstance(request_id, str) or not request_id or len(request_id) > 300:
        raise ContextInvalid("bounded request identity is required")
    scope = uuid5(NAMESPACE_URL, json.dumps([VERSION, identity(params), request_id, _chunker_id()], sort_keys=True))
    return _root() / str(scope) / stage


def _write_bytes(path, data):
    """Atomically publish exact bytes; inputs path/bytes, output URI, effects durable bounded file and staging link.

    A retained staging link keeps interrupted writes away from the published
    reference. No file is removed; completed links share the same stored bytes.
    """
    if len(data) > MAX_BUNDLE_BYTES:
        raise ContextInvalid("document stage exceeds byte bound")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or not path.parent.resolve().is_relative_to(_root()):
        raise ContextInvalid("document output escaped configured root")
    if path.exists():
        if path.is_symlink() or path.stat().st_size != len(data) or path.read_bytes() != data:
            raise ContextInvalid("existing document output differs")
        return path.as_uri()
    staged = path.with_name(f".{path.name}.staged-{uuid4()}")
    with staged.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(staged, path)
    except FileExistsError:
        if path.is_symlink() or path.stat().st_size != len(data) or path.read_bytes() != data:
            raise ContextInvalid("existing document output differs") from None
    if os.name != "nt":
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    return path.as_uri()


def _save(params, stage, **fields):
    """Persist a stage result; input metadata, output reference receipt, effects exclusive JSON write."""
    bundle = {"contract_version": VERSION, "stage": stage, "source": identity(params), "status": "complete", **fields}
    ref = _write_bytes(
        _path(params, stage + ".json"),
        json.dumps(bundle, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8"),
    )
    return _receipt(ref, bundle, params)


def _receipt(ref, bundle, params):
    """Return stable references plus current Temporal attempt metadata; inputs bundle/request, no side effects."""
    attempt = {}
    for key in ("request_id", "workflow_id", "temporal_run_id", "temporal_activity_id"):
        value = params.get(key)
        if value is not None and (not isinstance(value, str) or len(value) > 300):
            raise ContextInvalid(f"{key} must be bounded text")
        if value:
            attempt[key] = value
    return {
        "contract_version": VERSION,
        "stage": bundle["stage"],
        "status": "complete",
        "bundle_ref": ref,
        "attempt": attempt,
        **{key: bundle[key] for key in ("body_ref", "model_id", "chunker_id") if key in bundle},
        **bundle.get("counts", {}),
    }


def _read(params, stage, ref=None):
    """Read the exact bounded request stage; input reference, output validated bundle, effects filesystem read."""
    path = _path(params, stage + ".json")
    if ref != path.as_uri() or path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BUNDLE_BYTES:
        raise ContextInvalid(f"{stage} reference is unavailable or mismatched")
    try:
        bundle = json.loads(path.read_bytes())
    except (ValueError, UnicodeError):
        raise ContextInvalid("document stage is malformed") from None
    if not isinstance(bundle, dict) or (
        bundle.get("source") != identity(params)
        or bundle.get("contract_version") != VERSION
        or bundle.get("stage") != stage
        or bundle.get("status") != "complete"
    ):
        raise ContextInvalid("document stage identity differs")
    predecessors = {
        "decoded": ("retained_ref",),
        "prepared": ("decoded_ref",),
        "embedded": ("prepared_ref",),
        "published": ("prepared_ref", "embeddings_ref"),
        "verified": ("publication_ref",),
    }
    if any(params.get(key) and bundle.get(key) != params[key] for key in predecessors.get(stage, ())):
        raise ContextInvalid("document stage predecessor differs")
    if bundle.get("counts", {}).get("chunks", 0) > _bound(params, "max_chunks", MAX_CHUNKS):
        raise ContextInvalid("document exceeds chunk bound")
    return bundle


def _cached(params, stage):
    """Read an existing stage receipt when present; inputs request/stage, output optional receipt, effects read."""
    path = _path(params, stage + ".json")
    return _receipt(path.as_uri(), _read(params, stage, path.as_uri()), params) if path.exists() else None


def _source_bytes(params):
    """Read one configured file or exact provider object; inputs source, output bounded bytes, effects GET/read."""
    source = identity(params)
    uri = urlsplit(source["source_ref"])
    maximum = _bound(params, "max_source_bytes", MAX_SOURCE_BYTES)
    if uri.scheme == "file":
        root = Path(os.environ.get("AI_CONTEXT_SOURCE_ROOT", "/data/proffer/source-objects")).resolve()
        path = Path(unquote(uri.path[1:] if os.name == "nt" and re.match(r"^/[A-Za-z]:/", uri.path) else uri.path))
        if (
            path.is_symlink()
            or not path.is_file()
            or not path.resolve().is_relative_to(root)
            or path.stat().st_size > maximum
        ):
            raise ContextInvalid("document source unavailable or outside configured source root")
        with path.open("rb") as stream:
            body = stream.read(maximum + 1)
    else:
        import boto3

        endpoint = os.environ.get("AI_CONTEXT_B2_ENDPOINT_URL" if uri.scheme == "b2" else "AI_CONTEXT_S3_ENDPOINT_URL")
        options = {}
        credentials_path = os.environ.get("AI_CONTEXT_B2_CREDENTIALS_FILE") if uri.scheme == "b2" else None
        if credentials_path:
            path = Path(credentials_path)
            if not path.is_file() or path.stat().st_size > 16384:
                raise ContextInvalid("object credentials unavailable")
            credentials = json.loads(path.read_text(encoding="utf-8"))
            endpoint = endpoint or credentials.get("endpoint_url")
            options = {
                "aws_access_key_id": credentials["access_key_id"],
                "aws_secret_access_key": credentials["secret_access_key"],
                "region_name": credentials.get("region"),
            }
        if not endpoint:
            raise ContextInvalid("document object endpoint is required")
        args = {"Bucket": uri.netloc, "Key": unquote(uri.path.lstrip("/"))}
        if source["provider_version_id"]:
            args["VersionId"] = source["provider_version_id"]
        response = boto3.client("s3", endpoint_url=endpoint, **options).get_object(**args)
        if response.get("ContentLength", 0) > maximum:
            raise ContextInvalid("document exceeds source bound")
        try:
            body = response["Body"].read(maximum + 1)
        finally:
            response["Body"].close()
        if source["provider_version_id"] and response.get("VersionId") != source["provider_version_id"]:
            raise ContextInvalid("document provider version differs")
    if len(body) > maximum:
        raise ContextInvalid("document exceeds source bound")
    return body


def _body(params, retained):
    """Read retained source bytes independently of the original; inputs receipt, output bytes, effects bounded read."""
    path = _path(params, "body.raw")
    if (
        retained.get("body_ref") != path.as_uri()
        or path.is_symlink()
        or not path.is_file()
        or path.stat().st_size > _bound(params, "max_source_bytes", MAX_SOURCE_BYTES)
    ):
        raise ContextInvalid("retained document unavailable")
    data = path.read_bytes()
    if len(data) != retained["byte_count"]:
        raise ContextInvalid("retained document byte count differs")
    _check_expected_digest(params, data)
    return data


def _check_expected_digest(params, data):
    """Check caller-pinned bytes when supplied; input optional digest and bytes, no effects or mandatory hash gate."""
    expected = identity(params)["source_sha256"]
    if expected and hashlib.sha256(data).hexdigest() != expected:
        raise ContextInvalid("document differs from supplied source_sha256")


def retain(params):
    """Retain complete source bytes before decode; input source ref, output retained ref, effects durable source copy."""
    cached = _cached(params, "retained")
    if cached:
        _body(params, _read(params, "retained", cached["bundle_ref"]))
        return cached
    raw = _source_bytes(params)
    _check_expected_digest(params, raw)
    body_ref = _write_bytes(_path(params, "body.raw"), raw)
    return _save(params, "retained", body_ref=body_ref, byte_count=len(raw), counts={"records": 0})


def decode(params):
    """Decode retained bytes as strict UTF-8; input retained ref, output decoded ref, effects durable full text bundle."""
    retained = _read(params, "retained", params.get("retained_ref"))
    raw = _body(params, retained)
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        raise ContextInvalid("document must be strict UTF-8") from None
    if not text.strip() or len(raw) > _bound(params, "max_text_bytes", MAX_TEXT_BYTES):
        raise ContextInvalid("document text is empty or exceeds text bound")
    return _save(
        params,
        "decoded",
        retained_ref=params["retained_ref"],
        body_ref=retained["body_ref"],
        text=text,
        counts={"records": 1},
    )


def chunk(params, *, neural=None):
    """Partition exact Unicode text with Chonkie; input decoded ref, output prepared ref, effects inference and bundle write."""
    decoded = _read(params, "decoded", params.get("decoded_ref"))
    cached = _cached(params, "prepared")
    if cached:
        return cached
    from server.context_chunks.chunker import neural_text_spans

    text = decoded["text"]
    spans = neural_text_spans(text, max_chars=7000, neural=neural)
    if not spans or len(spans) > _bound(params, "max_chunks", MAX_CHUNKS):
        raise ContextInvalid("document exceeds chunk bound")
    cursor, chunks = 0, []
    headings = [(match.start(), match.group(0)) for match in re.finditer(r"(?m)^#{1,6}[^\n]*", text)]
    for index, (start, end) in enumerate(spans):
        if start != cursor or not start < end <= len(text):
            raise ContextInvalid("document chunk coverage differs")
        heading = next((value for offset, value in reversed(headings) if offset <= start), None)
        chunks.append(
            {
                "chunk_index": index,
                "start": start,
                "end": end,
                "offset_unit": "unicode_codepoint",
                "heading": heading,
                "text": text[start:end],
            }
        )
        cursor = end
    if cursor != len(text):
        raise ContextInvalid("document chunk coverage incomplete")
    return _save(
        params,
        "prepared",
        decoded_ref=params["decoded_ref"],
        body_ref=decoded["body_ref"],
        chunks=chunks,
        chunker_id=_chunker_id(),
        counts={"records": 1, "chunks": len(chunks)},
    )


def _vectors(vectors, count):
    """Validate ordered complete finite nonzero vectors; inputs vectors/count, output none, no side effects."""
    if (
        not isinstance(vectors, list)
        or len(vectors) != count
        or any(
            not isinstance(vector, list)
            or len(vector) != 2048
            or any(
                isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
                for value in vector
            )
            or not any(value != 0 for value in vector)
            for vector in vectors
        )
    ):
        raise RuntimeError("document embedding provider returned incomplete or invalid vectors")


def _embedder():
    """Create strict NIM transport with exact inputs and indices; output adapter, effects client allocation only."""
    from server.context_chunks.config import load_config
    from server.context_chunks.embed import NimEmbedder

    class ExactNimEmbedder(NimEmbedder):
        """Embed exact document passages without truncation; provider failures escape for Temporal retry."""

        def embed(self, texts):
            """Send ordered bounded exact passages; input texts, output vectors, effects remote embedding calls."""
            output = []
            for start in range(0, len(texts), self._config.embed_batch):
                inputs = texts[start : start + self._config.embed_batch]
                self.calls += 1
                response = self._http.post(
                    f"{self._config.embed_base_url}/embeddings",
                    json={
                        "model": self.model,
                        "input": inputs,
                        "input_type": "passage",
                        "encoding_format": "float",
                        "truncate": "NONE",
                    },
                    headers={"Authorization": f"Bearer {self._config.api_key}", "Content-Type": "application/json"},
                )
                if response.status_code != 200:
                    raise RuntimeError(f"document embedding failed: HTTP {response.status_code}")
                data = response.json().get("data", [])
                if (
                    not isinstance(data, list)
                    or any(not isinstance(item, dict) or type(item.get("index")) is not int for item in data)
                    or sorted(item["index"] for item in data) != list(range(len(inputs)))
                ):
                    raise RuntimeError("document embedding indices are incomplete or duplicated")
                vectors = [item["embedding"] for item in sorted(data, key=lambda item: item["index"])]
                _vectors(vectors, len(inputs))
                output.extend(vectors)
            return output

    return ExactNimEmbedder(load_config())


def embed(params, *, embedder=None):
    """Embed prepared passages atomically; input prepared ref, output embedded ref, effects NIM call and successful bundle write."""
    prepared = _read(params, "prepared", params.get("prepared_ref"))
    cached = _cached(params, "embedded")
    if cached:
        return cached
    embedder = embedder or _embedder()
    model_id = getattr(embedder, "model", None)
    if not isinstance(model_id, str) or not model_id:
        raise RuntimeError("document embedding model identity unavailable")
    vectors = embedder.embed([item["text"] for item in prepared["chunks"]])
    _vectors(vectors, len(prepared["chunks"]))
    return _save(
        params,
        "embedded",
        prepared_ref=params["prepared_ref"],
        body_ref=prepared["body_ref"],
        model_id=model_id,
        vectors=vectors,
        counts={
            **prepared["counts"],
            "vectors": len(vectors),
            "dimensions": 2048,
            "model_calls": getattr(embedder, "calls", 0),
        },
    )


def _store():
    """Open the explicitly configured existing document collection; output store, effects client allocation."""
    collection = os.environ.get("CONTEXT_SEARCH_DOCUMENT_COLLECTION", "")
    return ContextSearchStore(
        os.environ.get("CONTEXT_SEARCH_WEAVIATE_URL") or os.environ.get("CONTEXT_CHUNKS_WEAVIATE_URL", ""),
        collection,
        "text_nim",
    )


def _objects(params, store):
    """Build document objects against exact prerequisite refs; input request/store, output objects/bundle, effects bounded reads."""
    prepared = _read(params, "prepared", params.get("prepared_ref"))
    embedded = _read(params, "embedded", params.get("embeddings_ref"))
    if embedded.get("prepared_ref") != params["prepared_ref"]:
        raise ContextInvalid("document embedding predecessor differs")
    _vectors(embedded["vectors"], len(prepared["chunks"]))
    source = identity(params)
    objects = []
    for index, passage in enumerate(prepared["chunks"]):
        key = json.dumps(
            [
                VERSION,
                source,
                params["request_id"],
                prepared["chunker_id"],
                passage["start"],
                passage["end"],
                store.collection,
            ],
            sort_keys=True,
        )
        provenance = {
            **source,
            **{key: value for key, value in passage.items() if key != "text"},
            "body_ref": prepared["body_ref"],
            "prepared_ref": params["prepared_ref"],
            "request_id": params["request_id"],
        }
        properties = {
            "body": passage["text"],
            "search_text": passage["text"],
            "source_version_id": source["source_version_id"],
            "source_format": source["source_format"],
            "record_kind": "document",
            "origin_system": "probata",
            "extractor": VERSION,
            "ingest_run_id": params["request_id"],
            "embed_model": embedded["model_id"],
            "provenance": [json.dumps(provenance, ensure_ascii=False, sort_keys=True)],
        }
        objects.append(
            {
                "id": str(uuid5(NAMESPACE_URL, key)),
                "class": store.collection,
                "properties": properties,
                "vectors": {"text_nim": embedded["vectors"][index]},
            }
        )
    return objects, prepared


def _matches(actual, expected):
    """Compare properties and finite named vectors allowing float32 readback; output bool, no side effects."""
    if actual is None or actual.get("properties") != expected["properties"]:
        return False
    actual_vector = actual.get("vectors", {}).get("text_nim")
    expected_vector = expected["vectors"]["text_nim"]
    return (
        isinstance(actual_vector, list)
        and len(actual_vector) == 2048
        and any(value != 0 for value in actual_vector)
        and all(
            isinstance(a, (float, int))
            and not isinstance(a, bool)
            and math.isfinite(a)
            and math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-7)
            for a, b in zip(actual_vector, expected_vector)
        )
    )


def publish(params, *, store=None, beat=lambda _: None):
    """Publish complete document vectors additively; input refs, output publication ref, effects existing collection inserts/readback."""
    store = store or _store()
    objects, prepared = _objects(params, store)
    for obj in objects:
        beat("publishing document passage")
        prior = store.get(obj["id"])
        if prior is None:
            store.add(obj)
        elif not _matches(prior, obj):
            raise RuntimeError("existing document object or vector differs")
        if not _matches(store.get(obj["id"]), obj):
            raise RuntimeError("document publication readback differs")
    return _save(
        params,
        "published",
        prepared_ref=params["prepared_ref"],
        embeddings_ref=params["embeddings_ref"],
        body_ref=prepared["body_ref"],
        collection=store.collection,
        vector_name="text_nim",
        object_ids=[obj["id"] for obj in objects],
        counts={**prepared["counts"], "objects_written": len(objects)},
    )


def verify(params, *, store=None, beat=lambda _: None):
    """Read back every published document passage and vector; input publication ref, output verified ref, effects GETs and receipt write."""
    published = _read(params, "published", params.get("publication_ref"))
    store = store or _store()
    objects, prepared = _objects(params, store)
    if (
        published.get("prepared_ref") != params["prepared_ref"]
        or published.get("embeddings_ref") != params["embeddings_ref"]
        or published.get("collection") != store.collection
        or published.get("object_ids") != [obj["id"] for obj in objects]
    ):
        raise ContextInvalid("document publication coordinates differ")
    for obj in objects:
        beat("verifying document passage")
        if not _matches(store.get(obj["id"]), obj):
            raise RuntimeError("document object or vector readback differs")
    return _save(
        params,
        "verified",
        publication_ref=params["publication_ref"],
        body_ref=prepared["body_ref"],
        counts={**published["counts"], "objects_verified": len(objects)},
    )
