"""Retain and project UTF-8 documents through independent reference-only context stages.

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

import httpx

from server.analysis.ai_context import ContextInvalid, ContextSearchStore, _bound

VERSION = "document-context-v1"
MAX_SOURCE_BYTES = 33554432
MAX_TEXT_BYTES = 2097152
MAX_CHUNKS = 256
MAX_BUNDLE_BYTES = 33554432
PIPELINE_RECIPE = "document-scan-split-chonkie/v2"
LEGACY_RECIPE = "legacy-document-neural/v1"


def identity(params):
    """Validate document identity; inputs are source coordinates, output is stable metadata, with no I/O."""
    if params.get("contract_version") != VERSION:
        raise ContextInvalid("contract_version must be document-context-v1")
    ref = params.get("source_ref")
    if not isinstance(ref, str) or len(ref) > 4096:
        raise ContextInvalid("source_ref must be bounded")
    uri = urlsplit(ref)
    upload = re.fullmatch(r"upload://[0-9a-f]{64}", ref) is not None
    if (
        (uri.scheme not in {"file", "r2", "b2"} and not upload)
        or (not uri.path and not upload)
        or uri.query
        or uri.fragment
        or (uri.scheme == "file" and uri.netloc)
        or (uri.scheme != "file" and not uri.netloc)
    ):
        raise ContextInvalid("source_ref must be an exact configured source URI")
    if params.get("source_kind") not in {
        "narrative",
        "document",
        "ai_derived_document",
    } or params.get("source_format") not in {"plain_text", "markdown"}:
        raise ContextInvalid("unsupported document kind or format")
    attribution = params.get("attribution") or "unspecified"
    if attribution not in {"unspecified", "owner_account", "ai_derived", "mixed"}:
        raise ContextInvalid("unsupported attribution")
    source = {
        key: params.get(key)
        for key in (
            "source_ref",
            "provider_version_id",
            "source_version_id",
            "source_kind",
            "source_format",
            "title",
        )
    }
    source["attribution"] = attribution
    expected = params.get("source_sha256") or ""
    if not isinstance(expected, str) or (
        expected and not re.fullmatch(r"[0-9a-fA-F]{64}", expected)
    ):
        raise ContextInvalid("optional source_sha256 must be a SHA-256 digest")
    source["source_sha256"] = expected.lower()
    for key, value in source.items():
        if value is not None and (not isinstance(value, str) or len(value) > 4096):
            raise ContextInvalid(f"{key} must be bounded text")
    try:
        if (
            not source["source_version_id"]
            or UUID(source["source_version_id"]).int == 0
        ):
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


def _legacy_chunker_id():
    """Identify the exact document partition configuration; output version text, effects package metadata read only."""
    from server.context_chunks.chunker import chunker_version

    return (
        f"{VERSION}|neural_text_spans|{chunker_version('neural_distilbert', overlap=0)}"
        "|document_maxchars=7000|offset=unicode_codepoint"
    )


def _chunker_id():
    """Name the actual document-only paragraph/sentence construction without inference.

    Inputs: installed Chonkie version. Output: immutable recipe identity. Effects:
    package metadata read only. Use for fresh v2 generations, never relabel a
    previously retained neural generation under this construction.
    """
    from importlib.metadata import version

    return f"{PIPELINE_RECIPE}|chonkie={version('chonkie')}|paragraph-headings/v1|SentenceChunker(character,6000,0)|unicode_codepoint"


def _recipe(params):
    """Distinguish explicit v2 requests from unchanged legacy six-stage histories.

    Inputs: recorded pipeline_recipe. Output: supported literal. Effects: none.
    Missing values are legacy, not permission to upgrade historical generations.
    """
    value = params.get("pipeline_recipe") or LEGACY_RECIPE
    if value not in {PIPELINE_RECIPE, LEGACY_RECIPE}:
        raise ContextInvalid("unsupported document pipeline recipe")
    return value


def _generation(params, *, create=False, allow_unretained=False):
    """Resolve or freeze one explicit source/request/recipe generation directory.

    Inputs: v2 request, optional opaque generation_ref and frozen chunker_id.
    Output: validated directory and immutable generation metadata. Effects:
    bounded metadata read and, only for fresh retention, one additive write.
    Original source workflow remains stable across new workflow/run attempts.
    """
    source = identity(params)
    request_id = params.get("request_id")
    original = params.get("source_workflow_id")
    if not isinstance(request_id, str) or not request_id or len(request_id) > 300:
        raise ContextInvalid("bounded request identity is required")
    if (
        not isinstance(original, str)
        or re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", original) is None
    ):
        raise ContextInvalid("the recorded original source_workflow_id is required")
    ref = params.get("generation_ref")
    if ref:
        uri = urlsplit(ref)
        directory = Path(
            unquote(
                uri.path[1:]
                if os.name == "nt" and re.match(r"^/[A-Za-z]:/", uri.path)
                else uri.path
            )
        )
        if (
            uri.scheme != "file"
            or uri.netloc
            or uri.query
            or uri.fragment
            or len(ref) > 4096
            or not directory.is_absolute()
            or directory.parent != _root()
            or directory.is_symlink()
            or directory.as_uri() != ref
            or re.fullmatch(r"[0-9a-f-]{36}", directory.name) is None
        ):
            raise ContextInvalid(
                "document generation reference is outside the retained namespace"
            )
    else:
        chunker = _chunker_id()
        scope = uuid5(
            NAMESPACE_URL,
            json.dumps([VERSION, source, request_id, chunker], sort_keys=True),
        )
        directory = _root() / str(scope)
    path = directory / "generation.json"
    for key, name in {
        "retained_ref": "retained",
        "decoded_ref": "decoded",
        "scan_tag_ref": "scan_tag",
        "split_ref": "split",
        "prepared_ref": "prepared",
        "embeddings_ref": "embedded",
        "publication_ref": "published",
    }.items():
        if params.get(key) and params[key] != (directory / f"{name}.json").as_uri():
            raise ContextInvalid(
                "document predecessor belongs to another generation or legacy recipe; no relabelling is allowed"
            )
    expected = {
        "contract": "document-generation/v2",
        "source": source,
        "request_id": request_id,
        "pipeline_recipe": PIPELINE_RECIPE,
        "source_workflow_id": original,
        "generation_ref": directory.as_uri(),
    }
    if path.exists():
        if path.is_symlink() or path.stat().st_size > 65536:
            raise ContextInvalid("document generation metadata is unavailable")
        manifest = json.loads(path.read_bytes())
        if (
            not isinstance(manifest, dict)
            or any(manifest.get(key) != value for key, value in expected.items())
            or not isinstance(manifest.get("chunker_id"), str)
            or not manifest["chunker_id"]
            or (
                params.get("chunker_id")
                and params["chunker_id"] != manifest["chunker_id"]
            )
        ):
            raise ContextInvalid("document generation/recipe/source pins changed")
        return directory, manifest
    if not ref and not create and allow_unretained:
        return directory, {**expected, "chunker_id": _chunker_id()}
    if ref or not create:
        raise ContextInvalid(
            "document generation is not retained; use the original retention receipt"
        )
    from server.analysis.ai_context_segments import (
        DEFAULT_SEGMENT_BASE_URL,
        segment_model_id,
    )

    manifest = {
        **expected,
        "chunker_id": _chunker_id(),
        "scan_model_id": segment_model_id(),
        "scan_endpoint": os.environ.get("AI_CONTEXT_SEGMENT_BASE_URL", "").strip()
        or DEFAULT_SEGMENT_BASE_URL,
    }
    if params.get("chunker_id") and params["chunker_id"] != manifest["chunker_id"]:
        raise ContextInvalid(
            "requested document chunker differs from the installed recipe"
        )
    _write_bytes(
        path, json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode()
    )
    return directory, manifest


def _path(params, stage):
    """Locate generation storage from source, request and chunker config; output path, no source or model I/O."""
    request_id = params.get("request_id")
    if not isinstance(request_id, str) or not request_id or len(request_id) > 300:
        raise ContextInvalid("bounded request identity is required")
    if (
        not isinstance(stage, str)
        or "/" in stage
        or "\\" in stage
        or ".." in stage
        or len(stage) > 200
    ):
        raise ContextInvalid("invalid document stage name")
    if _recipe(params) == PIPELINE_RECIPE:
        return _generation(params, allow_unretained=True)[0] / stage
    scope = uuid5(
        NAMESPACE_URL,
        json.dumps(
            [VERSION, identity(params), request_id, _legacy_chunker_id()],
            sort_keys=True,
        ),
    )
    return _root() / str(scope) / stage


def _write_bytes(path, data, *, require_new=False):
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
        if require_new:
            raise FileExistsError(path)
        if (
            path.is_symlink()
            or path.stat().st_size != len(data)
            or path.read_bytes() != data
        ):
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
        if require_new:
            raise
        if (
            path.is_symlink()
            or path.stat().st_size != len(data)
            or path.read_bytes() != data
        ):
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
    bundle = {
        "contract_version": VERSION,
        "stage": stage,
        "source": identity(params),
        "status": "complete",
        **fields,
    }
    if _recipe(params) == PIPELINE_RECIPE:
        generation = _generation(params)[1]
        bundle.update(
            {
                key: generation[key]
                for key in (
                    "pipeline_recipe",
                    "generation_ref",
                    "chunker_id",
                    "source_workflow_id",
                    "request_id",
                )
            }
        )
    ref = _write_bytes(
        _path(params, stage + ".json"),
        json.dumps(bundle, ensure_ascii=False, sort_keys=True, allow_nan=False).encode(
            "utf-8"
        ),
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
        **{
            key: bundle[key]
            for key in (
                "body_ref",
                "model_id",
                "chunker_id",
                "pipeline_recipe",
                "generation_ref",
                "source_workflow_id",
            )
            if key in bundle
        },
        **bundle.get("counts", {}),
    }


def _read(params, stage, ref=None):
    """Read the exact bounded request stage; input reference, output validated bundle, effects filesystem read."""
    path = _path(params, stage + ".json")
    if (
        ref != path.as_uri()
        or path.is_symlink()
        or not path.is_file()
        or path.stat().st_size > MAX_BUNDLE_BYTES
    ):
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
        "scan_tag": ("decoded_ref",),
        "split": ("decoded_ref", "scan_tag_ref"),
        "prepared": ("decoded_ref", "scan_tag_ref", "split_ref"),
        "embedded": ("prepared_ref",),
        "published": ("prepared_ref", "embeddings_ref"),
        "verified": ("publication_ref",),
    }
    if _recipe(params) == PIPELINE_RECIPE:
        generation = _generation(params)[1]
        if any(
            bundle.get(key) != generation[key]
            for key in (
                "pipeline_recipe",
                "generation_ref",
                "chunker_id",
                "source_workflow_id",
                "request_id",
            )
        ):
            raise ContextInvalid("document stage generation pins differ")
    if any(
        params.get(key) and bundle.get(key) != params[key]
        for key in predecessors.get(stage, ())
    ):
        raise ContextInvalid("document stage predecessor differs")
    if bundle.get("counts", {}).get("chunks", 0) > _bound(
        params, "max_chunks", MAX_CHUNKS
    ):
        raise ContextInvalid("document exceeds chunk bound")
    return bundle


def _cached(params, stage):
    """Read an existing stage receipt when present; inputs request/stage, output optional receipt, effects read."""
    path = _path(params, stage + ".json")
    return (
        _receipt(path.as_uri(), _read(params, stage, path.as_uri()), params)
        if path.exists()
        else None
    )


def _source_bytes(params):
    """Read one configured file or exact provider object; inputs source, output bounded bytes, effects GET/read."""
    source = identity(params)
    uri = urlsplit(source["source_ref"])
    maximum = _bound(params, "max_source_bytes", MAX_SOURCE_BYTES)
    if uri.scheme == "upload":
        origin = os.environ.get("UPLOAD_ORIGIN_URL", "").rstrip("/")
        configured = urlsplit(origin)
        if (
            configured.scheme not in {"http", "https"}
            or not configured.hostname
            or configured.username
            or configured.password
            or configured.path not in {"", "/"}
            or configured.query
            or configured.fragment
        ):
            raise ContextInvalid(
                "the existing upload receipt service origin is not configured"
            )
        data = bytearray()
        with (
            httpx.Client(timeout=60, follow_redirects=False) as client,
            client.stream(
                "GET", f"{origin}/acquisition/upload/{uri.netloc}"
            ) as response,
        ):
            # The existing sealed-upload handler returns Content-Length without
            # ETag. Its upload locator is verified against the actual bytes below;
            # a supplied conflicting ETag still indicates a changed response.
            etag = response.headers.get("etag")
            if response.status_code != 200 or (
                etag is not None and etag.strip('"') != uri.netloc
            ):
                raise ContextInvalid(
                    "uploaded source receipt is unavailable or changed"
                )
            for part in response.iter_bytes():
                data.extend(part)
                if len(data) > maximum:
                    raise ContextInvalid("document exceeds source bound")
        body = bytes(data)
        if hashlib.sha256(body).hexdigest() != uri.netloc:
            raise ContextInvalid(
                "uploaded source bytes differ from their supplied receipt"
            )
    elif uri.scheme == "file":
        root = Path(
            os.environ.get("AI_CONTEXT_SOURCE_ROOT", "/data/proffer/source-objects")
        ).resolve()
        path = Path(
            unquote(
                uri.path[1:]
                if os.name == "nt" and re.match(r"^/[A-Za-z]:/", uri.path)
                else uri.path
            )
        )
        if (
            path.is_symlink()
            or not path.is_file()
            or not path.resolve().is_relative_to(root)
            or path.stat().st_size > maximum
        ):
            raise ContextInvalid(
                "document source unavailable or outside configured source root"
            )
        with path.open("rb") as stream:
            body = stream.read(maximum + 1)
    else:
        import boto3

        endpoint = os.environ.get(
            "AI_CONTEXT_B2_ENDPOINT_URL"
            if uri.scheme == "b2"
            else "AI_CONTEXT_S3_ENDPOINT_URL"
        )
        options = {}
        credentials_path = (
            os.environ.get("AI_CONTEXT_B2_CREDENTIALS_FILE")
            if uri.scheme == "b2"
            else None
        )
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
        response = boto3.client("s3", endpoint_url=endpoint, **options).get_object(
            **args
        )
        if response.get("ContentLength", 0) > maximum:
            raise ContextInvalid("document exceeds source bound")
        try:
            body = response["Body"].read(maximum + 1)
        finally:
            response["Body"].close()
        if (
            source["provider_version_id"]
            and response.get("VersionId") != source["provider_version_id"]
        ):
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
    if _recipe(params) == LEGACY_RECIPE:
        raise ContextInvalid(
            "legacy document generation lacks a retained checkpoint; do not relabel it as a new recipe"
        )
    raw = _source_bytes(params)
    _check_expected_digest(params, raw)
    _generation(params, create=True)
    body_ref = _write_bytes(_path(params, "body.raw"), raw)
    return _save(
        params,
        "retained",
        body_ref=body_ref,
        byte_count=len(raw),
        counts={"records": 0},
    )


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


def _journal(params):
    """Bind durable provider accounting to the exact current document generation.

    Inputs: frozen generation request. Output: journal. Effects: none at creation;
    each later call reserves an immutable source-wide budget before provider I/O.
    """
    from server.analysis.document_context_journal import DocumentProviderJournal

    return DocumentProviderJournal(
        identity(params),
        params["request_id"],
        lambda name: _path(params, name),
        _write_bytes,
        _bound(params, "max_model_calls", 512),
    )


def scan_tag(params, *, segmenter=None, beat=lambda _: None):
    """Retain document-specific topic metadata from bounded paragraph excerpts.

    Inputs: decoded_ref and frozen v2 pins, optional existing configured tagger.
    Output: scan_tag bundle reference and honest coverage counts. Effects:
    durable provider journal/calls only when configured, plus retained metadata.
    Missing/failed labels remain unavailable metadata; complete context text stays
    readable and may proceed to split/chunk without an admission gate.
    """
    from server.analysis.ai_context_segments import (
        DEFAULT_SEGMENT_BASE_URL,
        default_segmenter,
        segment_model_id,
    )
    from server.analysis import document_context_segments as segments
    from server.analysis.document_context_journal import ProviderOutcomeUnknown

    if _recipe(params) != PIPELINE_RECIPE:
        raise ContextInvalid("scan_tag requires the explicit document v2 recipe")
    decoded = _read(params, "decoded", params.get("decoded_ref"))
    cached = _cached(params, "scan_tag")
    if cached:
        return cached
    tagger = (
        default_segmenter()
        if segmenter is None
        else None
        if segmenter is False
        else segmenter
    )
    units = segments.paragraphs(decoded["text"])
    plan, unavailable, errors = [], 0, []
    journal = _journal(params)
    generation = _generation(params)[1]
    for start in range(0, len(units), segments.WINDOW_PARAGRAPHS):
        window = units[start : start + segments.WINDOW_PARAGRAPHS]
        beat("scanning document paragraph excerpts")
        prompt = segments.prompt(decoded["text"], window)
        status = "unavailable"
        if tagger:
            model = getattr(tagger, "model_id", None) or segment_model_id()
            endpoint = (
                os.environ.get("AI_CONTEXT_SEGMENT_BASE_URL", "").strip()
                or DEFAULT_SEGMENT_BASE_URL
            )
            request = {
                "model": model,
                "provider_endpoint": generation["scan_endpoint"],
                "prompt": prompt,
                "operation": "document-paragraph-topics/v1",
            }
            try:
                if model != generation["scan_model_id"] or (
                    segmenter is None and endpoint != generation["scan_endpoint"]
                ):
                    raise ContextInvalid(
                        "document tagger differs from this generation's frozen provider"
                    )
                raw = journal.execute(
                    "scan-tag",
                    request,
                    lambda prompt=prompt: tagger(prompt),
                    lambda value, window=window: segments.validate_reply(value, window),
                )
                plan.extend(segments.validate_reply(raw, window))
                continue
            except ProviderOutcomeUnknown as error:
                raise ContextInvalid(
                    "document scan/tag provider outcome is in-flight or unknown; no aggregate labels were published"
                ) from error
            except Exception as error:
                if journal.pending("scan-tag", request):
                    raise ContextInvalid(
                        "document scan/tag provider outcome is in-flight or unknown; no aggregate labels were published"
                    ) from error
                status = "unavailable_provider_outcome"
                errors.append(
                    {
                        "first_paragraph": window[0]["id"],
                        "error_type": type(error).__name__,
                    }
                )
        unavailable += 1
        plan.append(
            {
                "start": window[0]["start"],
                "end": window[-1]["end"],
                "topic": None,
                "tag_status": status,
            }
        )
    segments.verified_segments(decoded["text"], plan)
    return _save(
        params,
        "scan_tag",
        decoded_ref=params["decoded_ref"],
        body_ref=decoded["body_ref"],
        paragraphs=units,
        segments=plan,
        tagging_errors=errors,
        coverage={
            "unit": "native_document_paragraph",
            "excerpt_chars": segments.EXCERPT_CHARS,
            "window_paragraphs": segments.WINDOW_PARAGRAPHS,
            "full_body_scan": False,
        },
        counts={
            "records": 1,
            "paragraphs": len(units),
            "untagged_windows": unavailable,
            "model_calls": journal.consumed(),
        },
    )


def split(params):
    """Retain an exact document split plan from the preceding paragraph topic scan.

    Inputs: decoded_ref, scan_tag_ref and frozen v2 generation. Output: split_ref
    via bundle_ref. Effects: bounded retained reads/write only; no provider,
    parser, normalization or chunker. Source coordinates tile the entire body.
    """
    from server.analysis.document_context_segments import verified_segments

    if _recipe(params) != PIPELINE_RECIPE:
        raise ContextInvalid("split requires the explicit document v2 recipe")
    decoded = _read(params, "decoded", params.get("decoded_ref"))
    tagged = _read(params, "scan_tag", params.get("scan_tag_ref"))
    cached = _cached(params, "split")
    if cached:
        return cached
    plan = verified_segments(decoded["text"], tagged["segments"])
    return _save(
        params,
        "split",
        decoded_ref=params["decoded_ref"],
        scan_tag_ref=params["scan_tag_ref"],
        body_ref=decoded["body_ref"],
        segments=plan,
        coverage=tagged["coverage"],
        counts={
            "records": 1,
            "segments": len(plan),
            "untagged_windows": tagged["counts"]["untagged_windows"],
        },
    )


def chunk(params, *, neural=None):
    """Sentence-chunk exact document segments using the frozen v2 Chonkie recipe.

    Inputs: decoded_ref, scan_tag_ref, split_ref and generation pins. Output:
    prepared_ref via bundle_ref. Effects: local sentence chunking and one stage
    write only. Legacy cached chunks remain literal old generations; incomplete
    legacy generations are never silently re-chunked with the new construction.
    """
    decoded = _read(params, "decoded", params.get("decoded_ref"))
    cached = _cached(params, "prepared")
    if cached:
        return cached
    if _recipe(params) != PIPELINE_RECIPE:
        raise ContextInvalid(
            "legacy document generation has no completed chunk checkpoint; do not relabel its recipe"
        )
    if neural is not None:
        raise ContextInvalid(
            "the document v2 default is sentence chunking; neural requires a separate task-specific recipe"
        )
    if _generation(params)[1]["chunker_id"] != _chunker_id():
        raise ContextInvalid("installed chunker differs from this retained generation")
    before = _read(params, "split", params.get("split_ref"))
    _read(params, "scan_tag", params.get("scan_tag_ref"))
    from server.analysis.document_context_segments import chunks as document_chunks

    chunks = document_chunks(
        decoded["text"], before["segments"], _bound(params, "max_chunks", MAX_CHUNKS)
    )
    return _save(
        params,
        "prepared",
        decoded_ref=params["decoded_ref"],
        scan_tag_ref=params["scan_tag_ref"],
        split_ref=params["split_ref"],
        body_ref=decoded["body_ref"],
        chunks=chunks,
        segments=before["segments"],
        coverage=before["coverage"],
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
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                for value in vector
            )
            or not any(value != 0 for value in vector)
            for vector in vectors
        )
    ):
        raise RuntimeError(
            "document embedding provider returned incomplete or invalid vectors"
        )


def _embedder():
    """Create strict NIM transport with exact inputs and indices; output adapter, effects client allocation only."""
    from server.context_chunks.config import load_config
    from server.context_chunks.embed import NimEmbedder

    class ExactNimEmbedder(NimEmbedder):
        """Embed exact document passages without truncation; provider failures escape for Temporal retry."""

        def embed(self, texts):
            """Send exactly one journal-owned batch; input texts, output vectors, one provider call.

            The outer document stage owns batching and durable request leases.
            Never hide multiple model requests inside one uncheckpointed operation.
            """
            if not texts or len(texts) > self.batch_size:
                raise ContextInvalid("document embedding batch exceeds its pinned size")
            self.calls += 1
            response = self._http.post(
                f"{self._config.embed_base_url}/embeddings",
                json={
                    "model": self.model,
                    "input": texts,
                    "input_type": "passage",
                    "encoding_format": "float",
                    "truncate": "NONE",
                },
                headers={
                    "Authorization": f"Bearer {self._config.api_key}",
                    "Content-Type": "application/json",
                },
            )
            if response.status_code != 200:
                raise RuntimeError(
                    f"document embedding failed: HTTP {response.status_code}"
                )
            data = response.json().get("data", [])
            if (
                not isinstance(data, list)
                or any(
                    not isinstance(item, dict) or type(item.get("index")) is not int
                    for item in data
                )
                or sorted(item["index"] for item in data) != list(range(len(texts)))
            ):
                raise RuntimeError(
                    "document embedding indices are incomplete or duplicated"
                )
            vectors = [
                item["embedding"]
                for item in sorted(data, key=lambda item: item["index"])
            ]
            _vectors(vectors, len(texts))
            return vectors

    config = load_config()
    adapter = ExactNimEmbedder(config)
    adapter.batch_size = config.embed_batch
    adapter.provider_url = config.embed_base_url.rstrip("/") + "/embeddings"
    return adapter


def _target_configuration():
    """Read the explicit existing publication target before model or store writes.

    Inputs: server environment. Output: endpoint, existing collection and named
    vector. Effects: none. No collection, source identity or credential is invented.
    """
    base = (
        os.environ.get("CONTEXT_SEARCH_WEAVIATE_URL")
        or os.environ.get("CONTEXT_CHUNKS_WEAVIATE_URL", "")
    ).rstrip("/")
    collection = os.environ.get("CONTEXT_SEARCH_DOCUMENT_COLLECTION", "")
    uri = urlsplit(base)
    if (
        uri.scheme not in {"http", "https"}
        or not uri.hostname
        or uri.username
        or uri.password
        or uri.path not in {"", "/"}
        or uri.query
        or uri.fragment
        or re.fullmatch(r"[A-Z][A-Za-z0-9]*", collection) is None
    ):
        raise ContextInvalid(
            "an explicit existing document publication target is required before model work"
        )
    return {"weaviate_url": base, "collection": collection, "vector_name": "text_nim"}


def _publication_plan(params, *, embedder=None):
    """Freeze target/model/batch/original-workflow pins before the first embedding.

    Inputs: prepared generation and, on first creation, exact adapter metadata.
    Output: immutable plan. Effects: bounded retained read or additive metadata
    write. Changed configuration blocks processing, rather than writing another
    target or changing already published properties on a resumed attempt.
    """
    if _recipe(params) != PIPELINE_RECIPE:
        raise ContextInvalid(
            "legacy provider/publication target is unpinned; reconcile the original generation"
        )
    generation = _generation(params)[1]
    target = _target_configuration()
    expected = {
        "source": identity(params),
        "request_id": params["request_id"],
        "prepared_ref": params["prepared_ref"],
        **{
            key: generation[key]
            for key in (
                "pipeline_recipe",
                "generation_ref",
                "chunker_id",
                "source_workflow_id",
            )
        },
        **target,
    }
    path = _path(params, "publication-plan.json")
    if path.exists():
        if path.is_symlink() or path.stat().st_size > 65536:
            raise ContextInvalid("document publication plan is unavailable")
        plan = json.loads(path.read_bytes())
        if (
            not isinstance(plan, dict)
            or any(plan.get(key) != value for key, value in expected.items())
            or not isinstance(plan.get("model_id"), str)
            or not plan["model_id"]
            or type(plan.get("batch_size")) is not int
            or not 1 <= plan["batch_size"] <= 256
            or plan.get("dimensions") != 2048
        ):
            raise ContextInvalid(
                "document publication target, model or generation pins changed"
            )
        return plan
    if embedder is None:
        raise ContextInvalid(
            "document generation has no immutable provider/publication plan"
        )
    model = getattr(embedder, "model", None)
    batch_size = getattr(embedder, "batch_size", 32)
    if (
        not isinstance(model, str)
        or not model
        or type(batch_size) is not int
        or not 1 <= batch_size <= 256
    ):
        raise ContextInvalid("document embedding model/batch identity is unavailable")
    plan = {
        **expected,
        "model_id": model,
        "batch_size": batch_size,
        "dimensions": 2048,
        "provider_endpoint": getattr(embedder, "provider_url", None),
        "adapter": "injected" if not getattr(embedder, "provider_url", None) else "nim",
    }
    _write_bytes(
        path,
        json.dumps(plan, sort_keys=True, ensure_ascii=False, allow_nan=False).encode(),
    )
    return plan


def _batch_request(plan, inputs):
    """Describe one exact embedding request independently of current attempt IDs.

    Inputs: frozen plan and literal source passages. Output: journal identity.
    Effects: none. Keep model, endpoint, dimensions and publication target bound
    so changed provider settings cannot accidentally reuse another vector space.
    """
    return {
        "plan": plan,
        "inputs": inputs,
        "input_type": "passage",
        "encoding_format": "float",
        "truncate": "NONE",
    }


def embed(params, *, embedder=None):
    """Embed exact prepared passages through durable per-batch leases and outcomes.

    Inputs: prepared_ref and frozen v2 generation/target. Output: embeddings_ref
    via bundle_ref. Effects: model calls only after exclusive durable intent;
    successful batches survive later failure, and unknown outcomes block replay.
    No provider substitution, target switching or new request ID is a retry path.
    """
    prepared = _read(params, "prepared", params.get("prepared_ref"))
    if _recipe(params) != PIPELINE_RECIPE:
        raise ContextInvalid(
            "legacy embedding has no durable provider accounting; reconcile before model work"
        )
    path = _path(params, "publication-plan.json")
    adapter = embedder
    created = False
    if not path.exists():
        _target_configuration()
        if adapter is None:
            adapter, created = _embedder(), True
        plan = _publication_plan(params, embedder=adapter)
    else:
        plan = _publication_plan(params)
    cached = _cached(params, "embedded")
    journal = _journal(params)
    texts = [item["text"] for item in prepared["chunks"]]
    vectors = []
    try:
        for start in range(0, len(texts), plan["batch_size"]):
            inputs = texts[start : start + plan["batch_size"]]
            request = _batch_request(plan, inputs)

            def validate(value, count=len(inputs)):
                """Check one retained embedding batch against its frozen input count."""
                return _vectors(value, count)

            if cached:
                batch = journal.completed("embedding", request, validate)
            else:

                def perform(inputs=inputs):
                    """Invoke exactly one frozen embedding batch after its durable intent."""
                    nonlocal adapter, created
                    if adapter is None:
                        adapter, created = _embedder(), True
                    if (
                        getattr(adapter, "model", None) != plan["model_id"]
                        or getattr(adapter, "provider_url", None)
                        != plan["provider_endpoint"]
                        or getattr(adapter, "batch_size", 32) != plan["batch_size"]
                    ):
                        raise ContextInvalid(
                            "document embedding adapter differs from the immutable provider plan"
                        )
                    return adapter.embed(inputs)

                batch = journal.execute("embedding", request, perform, validate)
            vectors.extend(batch)
        _vectors(vectors, len(texts))
        if cached:
            before = _read(params, "embedded", cached["bundle_ref"])
            if (
                before.get("vectors") != vectors
                or before.get("publication_plan") != plan
            ):
                raise ContextInvalid(
                    "aggregate embedding differs from its durable batch outcomes"
                )
            return cached
        return _save(
            params,
            "embedded",
            prepared_ref=params["prepared_ref"],
            body_ref=prepared["body_ref"],
            model_id=plan["model_id"],
            publication_plan=plan,
            vectors=vectors,
            counts={
                **prepared["counts"],
                "vectors": len(vectors),
                "dimensions": 2048,
                "model_calls": journal.consumed(),
            },
        )
    finally:
        if created and adapter is not None and hasattr(adapter, "_http"):
            adapter._http.close()


def _store():
    """Open the explicitly configured existing document collection; output store, effects client allocation."""
    collection = os.environ.get("CONTEXT_SEARCH_DOCUMENT_COLLECTION", "")
    return ContextSearchStore(
        os.environ.get("CONTEXT_SEARCH_WEAVIATE_URL")
        or os.environ.get("CONTEXT_CHUNKS_WEAVIATE_URL", ""),
        collection,
        "text_nim",
    )


def _objects(params, store):
    """Build document objects against exact prerequisite refs; input request/store, output objects/bundle, effects bounded reads."""
    prepared = _read(params, "prepared", params.get("prepared_ref"))
    embedded = _read(params, "embedded", params.get("embeddings_ref"))
    plan = _publication_plan(params)
    if (
        embedded.get("publication_plan") != plan
        or embedded.get("model_id") != plan["model_id"]
        or store.collection != plan["collection"]
        or store.vector_name != plan["vector_name"]
        or store.base.rstrip("/") != plan["weaviate_url"]
    ):
        raise ContextInvalid(
            "document publication store/model differs from the immutable target plan"
        )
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
            "workflow_id": plan["source_workflow_id"],
            "source_workflow_id": plan["source_workflow_id"],
            "pipeline_recipe": plan["pipeline_recipe"],
            "generation_ref": plan["generation_ref"],
            "chunker_id": plan["chunker_id"],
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
