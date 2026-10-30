"""Expose the native fresh dataset module through the existing authenticated Workbench.

Inputs: dataset operations and explicit original uploads. Outputs: backend records
or exact original streams. Effects: fixed hosted service calls and additive B2 writes.
"""

import os
import re
from typing import Annotated
from urllib.parse import parse_qsl, unquote, urlsplit

import httpx
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response, StreamingResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from app.repo.dataset_uploads import retain_original
from app.runtime.analysis import _actor_headers
from app.service.matter_mode import configured_court_case_id, configured_matter_id
from app.service.proffer import ProfferError, _service_authorization_headers

router = APIRouter(prefix="/api/datasets", tags=["datasets"])
MAX_JSON = 4 * 1024 * 1024


def same_original(left: str, right: str, provider_version: str) -> bool:
    """Compare exact B2 object coordinates while retaining the independently verified version.

    Inputs: listed and canonical original references plus provider version. Output:
    whether they identify the same object. Effects: none; use when the canonical
    reference explicitly carries versionId and the browser listing does not.
    """
    locations = [urlsplit(value) for value in (left, right)]
    if any(value.scheme != "b2" or not value.netloc or value.username or value.password or value.fragment
           for value in locations):
        return False
    if (locations[0].netloc, unquote(locations[0].path)) != (locations[1].netloc, unquote(locations[1].path)):
        return False
    return all(key == "versionId" and value == provider_version
               for location in locations for key, value in parse_qsl(location.query, keep_blank_values=True))


class SourceLink(BaseModel):
    """Attach an explicitly selected catalog version, without importing historical derivatives."""

    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=1)
    name: str = Field(min_length=1, max_length=256)
    source_ref: str = Field(min_length=1, max_length=2048)
    provider_version_id: str = Field(min_length=1, max_length=512)
    root_id: str = Field(min_length=1, max_length=64)
    key: str = Field(min_length=1, max_length=1024)
    expected_byte_length: int = Field(ge=0)
    expected_etag: str | None = Field(default=None, max_length=512)
    unit_id: str | None = Field(default=None, max_length=512)
    occurrence_id: str | None = Field(default=None, max_length=512)
    version_id: str | None = Field(default=None, max_length=512)
    source_kind: str
    attribution: str
    parser_id: str = Field(min_length=1, max_length=256)


@router.post("/{dataset_id}/documents/link", status_code=201)
async def link_document(dataset_id: str, body: SourceLink, request: Request) -> Response:
    """Revalidate an existing original and attach its authoritative Intake source identity.

    Inputs: catalog selection, exact provider pin and displayed revision. Output:
    native document membership. Effects: original HEAD, canonical unit resolution and
    curation metadata only; existing unit/occurrence/version identity is preserved.
    """
    from app.service.source_inspection import SourceInspectionError, read_source_version
    from app.types.source_inspection import SourceInspectionRequest
    connection(request)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", dataset_id):
        raise HTTPException(422, "Invalid dataset identity")
    if body.source_kind not in {"document", "image", "ai_conversation", "human_messaging", "geodata"} or body.attribution not in {"unknown", "first_party", "second_party", "owner_ai"}:
        raise HTTPException(422, "Select supported source type and attribution")
    try:
        pin = await run_in_threadpool(read_source_version, SourceInspectionRequest(
            root_id=body.root_id, key=body.key, source_ref=body.source_ref,
            expected_byte_length=body.expected_byte_length, expected_etag=body.expected_etag,
            expected_provider_version_id=body.provider_version_id))
    except SourceInspectionError as exc:
        raise HTTPException(exc.status_code, exc.detail) from None
    origin, headers = connection(request)
    coordinates = {"source_ref": pin.source_ref, "provider_version_id": pin.provider_version_id,
                   **{key: value for key in ("unit_id", "occurrence_id", "version_id")
                      if (value := getattr(body, key)) is not None}}
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resolved = await client.get(origin + "/context/unit-catalog/resolve", headers=headers, params=coordinates)
    except httpx.HTTPError:
        raise HTTPException(503, "Intake unit resolution is unavailable") from None
    if resolved.status_code != 200:
        return Response(resolved.content, status_code=resolved.status_code, media_type="application/json")
    envelope = resolved.json()
    source = envelope.get("source")
    if (not isinstance(source, dict) or source.get("matter_id") != str(configured_matter_id("LIVE"))
            or not isinstance(source.get("source_ref"), str)
            or not same_original(source["source_ref"], pin.source_ref, pin.provider_version_id)
            or source.get("provider_version_id") != pin.provider_version_id
            or any(not isinstance(source.get(key), str) or not source[key] for key in ("unit_id", "occurrence_id", "version_id"))
            or any(getattr(body, key) is not None and source.get(key) != getattr(body, key)
                   for key in ("unit_id", "occurrence_id", "version_id"))):
        raise HTTPException(502, "Intake resolution did not preserve the selected canonical source identity")
    payload = {"expected_revision": body.expected_revision, "name": body.name, "parser_id": body.parser_id,
               "source": source, "metadata": {"unit_catalog": envelope.get("catalog", {}),
                                               "source_selection": envelope.get("selection", {})}}
    response = await backend(request, "POST", "/" + dataset_id + "/documents", payload=payload)
    return Response(response.content, status_code=response.status_code, media_type="application/json", headers={"Cache-Control": "no-store"})


def connection(request: Request) -> tuple[str, dict]:
    """Bind trusted actor/case and the fixed Intake service without accepting client credentials.

    Input: authenticated request. Output: configured service origin and headers.
    Effects: mounted credential read only; reject Dev without silently changing scope.
    """
    mode = request.query_params.get("mode", "LIVE")
    if mode != "LIVE":
        raise HTTPException(409, "Dataset Dev isolation is not available; the selected mode was not changed")
    url = os.environ.get("INTAKE_DISCOVERY_INDEX_URL", "").rstrip("/")
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.query or parsed.fragment:
        raise HTTPException(503, "The native dataset service is not configured")
    headers = {**_service_authorization_headers(), **_actor_headers(request),
               "X-Propria-Operating-Mode": "LIVE",
               "X-Propria-Matter-Id": str(configured_matter_id("LIVE")),
               "X-Propria-Court-Case-Id": str(configured_court_case_id("LIVE"))}
    headers["X-Propria-Subject"] = headers["X-authentik-uid"]
    if request.headers.get("Idempotency-Key"):
        if len(request.headers["Idempotency-Key"]) > 512:
            raise HTTPException(422, "Idempotency-Key exceeds its bound")
        headers["Idempotency-Key"] = request.headers["Idempotency-Key"]
    return url, headers


async def backend(request: Request, method: str, path: str, *, payload: dict | None = None) -> httpx.Response:
    """Call one allowlisted native dataset operation and preserve its explicit HTTP result.

    Inputs: trusted method/path and optional bounded JSON. Output: upstream response.
    Effects: hosted HTTP only; never falls back to historical Proffer/package stores.
    """
    try:
        url, headers = connection(request)
        async with httpx.AsyncClient(timeout=60) as client:
            return await client.request(method, url + "/datasets" + path, headers=headers,
                                        params=[(k, v) for k, v in request.query_params.multi_items() if k != "mode"],
                                        **({"json": payload} if payload is not None else {}))
    except ProfferError as exc:
        raise HTTPException(exc.status_code, exc.detail) from None
    except httpx.HTTPError:
        raise HTTPException(503, "The native dataset service is unavailable") from None


@router.post("/{dataset_id}/documents/upload", status_code=201)
async def upload_document(dataset_id: str, request: Request, file: Annotated[UploadFile, File()],
                          expected_revision: Annotated[int, Form(ge=1)],
                          source_kind: Annotated[str, Form()] = "document",
                          attribution: Annotated[str, Form()] = "unknown",
                          parser_id: Annotated[str | None, Form()] = None) -> Response:
    """Retain an original in B2 then explicitly attach its exact version to this dataset.

    Inputs: multipart file, displayed dataset revision and source attribution.
    Output: real membership or conflict. Effects: unique B2 original write and native
    membership mutation; parsing is a separate explicit Activity workflow.
    """
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", dataset_id):
        raise HTTPException(422, "Invalid dataset identity")
    if source_kind not in {"document", "image", "ai_conversation", "human_messaging", "geodata"} or attribution not in {"unknown", "first_party", "second_party", "owner_ai"}:
        raise HTTPException(422, "Select an explicit supported source type and attribution")
    current = await backend(request, "GET", "/" + dataset_id)
    if current.status_code != 200:
        return Response(current.content, status_code=current.status_code, media_type="application/json")
    value = current.json()
    if value.get("revision") != expected_revision:
        raise HTTPException(409, "Dataset revision changed; refresh before uploading")
    size = file.size
    limit = int(os.environ.get("MAX_UPLOAD_MB", "200")) * 1024 * 1024
    if size is None or size < 0 or size > limit:
        raise HTTPException(413, "Original upload exceeds the configured size limit")
    try:
        pin = await run_in_threadpool(retain_original, file.file, file.filename or "", file.content_type or "application/octet-stream", size)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except Exception:
        raise HTTPException(503, "Original retention failed or returned no exact provider version; no processing was started") from None
    from app.repo.object_store_client import get_source_root
    root_id = os.environ.get("DATASETS_ORIGINAL_ROOT_ID", "b2-vault")
    root = get_source_root(root_id)
    original = urlsplit(pin["source_ref"])
    key = unquote(original.path.removeprefix("/"))
    if original.netloc != root.bucket or not key.startswith(root.key_prefix):
        raise HTTPException(502, "Retained original differs from its configured source root")
    relative_key = key[len(root.key_prefix):]
    linked = await link_document(dataset_id, SourceLink(
        expected_revision=expected_revision, name=file.filename or "",
        source_ref=root.source_ref(relative_key), provider_version_id=pin["provider_version_id"],
        root_id=root_id, key=relative_key, expected_byte_length=size,
        source_kind=source_kind, attribution=attribution, parser_id=parser_id or "plain_text"), request)
    if linked.status_code == 404:
        import json
        return Response(json.dumps({"detail": {"code": "intake_unit_not_registered",
            "message": "The original is retained in B2. Continue unit discovery in Intake before adding its canonical source to this collection.",
            "original": {"source_ref": root.source_ref(relative_key), "provider_version_id": pin["provider_version_id"],
                         "root_id": root_id, "key": relative_key, "byte_length": size}}}),
            status_code=409, media_type="application/json", headers={"Cache-Control": "no-store"})
    return linked



@router.api_route("", methods=["GET", "POST"])
@router.api_route("/{dataset_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def dataset_operation(request: Request, dataset_path: str = "") -> Response:
    """Forward dataset CRUD, documents, chunks, metadata, retrieval, artifacts and logs.

    Inputs: authenticated fixed-module route and bounded body. Outputs: native JSON
    or exact original bytes/ranges. Effects: native dataset operations only; originals
    are streamed separately and no request can select another upstream service.
    """
    if dataset_path and (not re.fullmatch(r"[A-Za-z0-9_.:/-]+", dataset_path) or any(part in {".", ".."} for part in dataset_path.split("/"))):
        raise HTTPException(422, "Invalid dataset route")
    path = "/" + dataset_path if dataset_path else ""
    if request.method == "GET" and path.endswith("/original"):
        url, headers = connection(request)
        if request.headers.get("Range"):
            headers["Range"] = request.headers["Range"]
        client = httpx.AsyncClient(timeout=60)
        try:
            response = await client.send(client.build_request("GET", url + "/datasets" + path, headers=headers), stream=True)
        except httpx.HTTPError:
            await client.aclose()
            raise HTTPException(503, "Original reader unavailable") from None
        async def close():
            """Close the exact original response and connection after stream or cancellation."""
            await response.aclose()
            await client.aclose()
        allowed = {k: v for k, v in response.headers.items() if k.lower() in {"content-type", "content-length", "content-range", "content-disposition", "accept-ranges", "etag"}}
        allowed.update({"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox"})
        return StreamingResponse(response.aiter_bytes(1024 * 1024), status_code=response.status_code, headers=allowed, background=BackgroundTask(close))
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > MAX_JSON:
            raise HTTPException(413, "Dataset operation exceeds the request bound")
    payload = None
    if raw:
        import json
        try:
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ValueError()
        except (ValueError, UnicodeDecodeError):
            raise HTTPException(422, "Dataset operation requires a JSON object") from None
    response = await backend(request, request.method, path, payload=payload)
    return Response(response.content, status_code=response.status_code, media_type="application/json", headers={"Cache-Control": "no-store"})
