"""Expose source-grounded intermediate operations in the one Platform API."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from server.analysis.intermediate.validation import validate_bundle
from server.analysis.intermediate.views import affected_revisions, render_living_views
from server.contracts.intermediate import (
    BundleValidation,
    CapturedInputSnapshot,
    ExternalObject,
    IntermediateBundle,
    record_adapter,
)
from server.contracts.intermediate_graph import RevisionRef, StrictModel
from server.contracts.intermediate_extraction import LoadedSelection


class ValidateRequest(StrictModel):
    """A bounded validation request; declared input is not a source-store readback."""

    bundle: IntermediateBundle
    external: list[ExternalObject] = Field(max_length=5000)
    snapshot: CapturedInputSnapshot | None = None


class PrepareRequest(StrictModel):
    """Select one conversation inside an exact current adopted-package revision."""

    membership_revision: int = Field(ge=1)
    loaded: LoadedSelection


class PublishRequest(PrepareRequest):
    """Commit only freshly re-resolved source matching the preview digest."""

    preparation_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class ContextProductsRequest(StrictModel):
    """Private Temporal handoff; every source pin comes from the preceding verified Activity."""

    subject: str = Field(min_length=1, max_length=512)
    matter_id: str = Field(min_length=1, max_length=512)
    package_id: str = Field(min_length=1, max_length=512)
    occurrence_id: str = Field(min_length=1, max_length=512)
    version_id: str = Field(min_length=1, max_length=512)
    generation_id: str = Field(min_length=1, max_length=512)


class ReviewRequest(StrictModel):
    """An authenticated owner's source check, distinct from factual support."""

    target: RevisionRef
    request_key: str = Field(min_length=1, max_length=256)
    disposition: str = Field(pattern=r"^(source_checked|rejected|needs_review)$")
    rationale: str = Field(min_length=1, max_length=4000)
    expected_review_ref: str | None = None


class ReviewReadRequest(StrictModel):
    """Select an exact source-review history without caller-authored scope or actor."""

    target: RevisionRef
    after_sequence: int = Field(default=0, ge=0)


def _principal(request: Request, *, owner_review: bool = False) -> tuple[str, str]:
    """Use existing context-reader identity/case; only human source review requires the owner."""
    subject = str(getattr(request.state, "subject_uid", "") or "").strip()
    if not subject:
        raise HTTPException(403, "Intermediate source access requires the existing signed-in Workbench identity")
    from propria_containerkit.membership_api import is_owner
    from app.service.matter_mode import configured_matter_id

    if owner_review and not is_owner(subject, str(getattr(request.state, "principal", "") or "")):
        raise HTTPException(403, "A human source-review disposition requires the existing container owner's identity")
    return subject, str(configured_matter_id())


def work_products(request: Request) -> dict[str, Any]:
    """GET /v1/work-products — WP01–WP08 living output status.

    Live query over published intermediate records via IntermediateStore and
    render_living_views(); never stored links. Every WP keeps
    ``evidence_promoted: false``.
    """
    import sys

    store_mod = sys.modules.get("server.analysis.intermediate.store")
    if store_mod is None:
        import server.analysis.intermediate.store as store_mod
    IntermediateStore = store_mod.IntermediateStore

    views_mod = sys.modules.get("server.analysis.intermediate.views")
    if views_mod is None:
        import server.analysis.intermediate.views as views_mod

    actor, matter = _principal(request)
    container_ref = getattr(request.state, "container_id", "") or ""

    items: list[dict[str, Any]] = []
    for index, (key, _title, _kinds) in enumerate(views_mod.LIVING_OUTPUTS, start=1):
        items.append({
            "wp_id": f"WP{index:02d}",
            "key": key,
            "title": _title,
            "updated_at": None,
            "record_count": 0,
            "open_items": 0,
            "evidence_promoted": False,
        })

    try:
        studio = getattr(request.app.state, "container_studio", None)
        workspace = studio.workspace if studio is not None else None
        if workspace is not None:
            store = IntermediateStore(workspace)
            publications = store.list_publications(
                matter_ref=matter, container_ref=container_ref, package_ids=set()
            )
            if publications["items"]:
                latest = publications["items"][0]
                saved = store.read(
                    latest["publication_id"],
                    matter_ref=matter,
                    container_ref=container_ref,
                )
                views = views_mod.render_living_views(saved["bundle"])
                by_key = {view["id"]: view for view in views}
                for item in items:
                    view = by_key.get(item["key"])
                    if view is not None:
                        item["record_count"] = len(view.get("records", []))
                        item["updated_at"] = saved.get("digest")
                        item["evidence_promoted"] = bool(view.get("evidence_promoted", False))
    except Exception:
        # Fail closed: return the eight WP shells with zero counts.
        pass

    return {"items": items, "count": len(items)}


def _service(request: Request):
    """Return a service bound to the existing connected platform workspace."""
    from server.analysis.intermediate.service import IntermediateService

    studio = getattr(request.app.state, "container_studio", None)
    if studio is None or studio.workspace is None:
        raise HTTPException(503, "Container Studio workspace is unavailable; restore its existing connection")
    error = getattr(studio.app.state, "database_error", None)
    if error:
        raise HTTPException(503, error)
    return IntermediateService(studio.workspace)


def _record_store(service):
    """Resolve platform storage at point of use and report missing settings locally."""
    try:
        return service.store
    except RuntimeError as error:
        raise HTTPException(503, str(error)) from None


async def _invoke(operation, *args, **kwargs):
    """Execute one synchronous domain operation without blocking the HTTP loop."""
    try:
        return await run_in_threadpool(operation, *args, **kwargs)
    except PermissionError as error:
        raise HTTPException(403, str(error)) from None
    except LookupError as error:
        raise HTTPException(404, str(error)) from None
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    except RuntimeError as error:
        raise HTTPException(503, str(error)) from None


def register_intermediate_routes(app: FastAPI) -> None:
    """Register additive contracts/source operations before the existing SPA fallback.

    Inputs: the existing Platform app. Output: none. Effects: route registration
    only; no database connection, schema writes, model calls or startup work.
    Source reads/writes derive identity and matter from the current host boundary.
    """

    app.add_api_route("/v1/work-products", work_products, methods=["GET"], tags=["work-products"],
                      summary="WP01-WP08 living output status")

    @app.post("/v1/intermediate/context-products", tags=["intermediate"])
    async def context_products(body: ContextProductsRequest, request: Request) -> dict[str, Any]:
        """Execute the existing private worker's deterministic context-products Activity.

        Input: trusted tailnet Temporal identity and exact generation references.
        Output: verified publication refs/counts only. Effects: bounded context
        writes, without originals, model calls, chunking or evidence promotion.
        Browser callers use the signed-in preview/publication operations below.
        """
        from app.service.matter_mode import configured_matter_id

        if body.matter_id != str(configured_matter_id()):
            raise HTTPException(409, "Context-products matter does not match the configured case")
        return await _invoke(
            _service(request).recover_generation,
            body.package_id,
            matter_ref=body.matter_id,
            actor=body.subject,
            occurrence_id=body.occurrence_id,
            version_id=body.version_id,
            generation_id=body.generation_id,
        )

    @app.get("/api/intermediate/schema", tags=["intermediate"])
    async def schema() -> dict[str, Any]:
        """Return generated JSON Schema for the 31 intermediate record variants; no data reads."""
        return record_adapter.json_schema()

    @app.post("/api/intermediate/validate", response_model=BundleValidation, tags=["intermediate"])
    async def validate(body: ValidateRequest) -> BundleValidation:
        """Check supplied structures/references/spans without registering sources or assessing truth.

        Input is a bounded candidate/input set. Output is every validation finding.
        No store or model is called; this is not a source-store existence proof.
        """
        return validate_bundle(body.bundle, body.external, body.snapshot)

    base = "/api/intermediate/containers/{container_id}/packages/{package_id}"

    @app.get("/api/intermediate/containers/{container_id}/overview", tags=["intermediate"])
    async def overview(container_id: str, request: Request) -> dict[str, Any]:
        """Read current adopted context and exact saved outputs for the existing workspace cards.

        Input: existing container. Output: verified generations/publications and
        independent stage states. Effects: authorized bounded reads only; no
        parsing, model calls, publication, review or evidence promotion.
        """
        actor, matter = _principal(request)
        return await _invoke(_service(request).overview, container_id, matter_ref=matter, actor=actor)

    @app.post(base + "/preview", tags=["intermediate"])
    async def preview(container_id: str, package_id: str, body: PrepareRequest, request: Request) -> dict[str, Any]:
        """Preview source accounts and exact tangible works from one adopted conversation.

        Inputs: exact current membership and bounded conversation selection.
        Output: packet/input snapshot, source pins and preview digest. Reads the
        actual authorized source; performs no model calls or content writes.
        """
        actor, matter = _principal(request)
        return await _invoke(
            _service(request).prepare,
            container_id,
            package_id,
            matter_ref=matter,
            actor=actor,
            membership_revision=body.membership_revision,
            loaded=body.loaded,
        )

    @app.post(base + "/publish", tags=["intermediate"])
    async def publish(container_id: str, package_id: str, body: PublishRequest, request: Request) -> dict[str, Any]:
        """Persist only freshly server-resolved context matching the exact preview digest.

        No client-authored source text, actor or case identity is accepted.
        Effects: immutable context records and publication, independently read
        back. This performs no analytical judgment, evidence promotion or release.
        """
        actor, matter = _principal(request)
        service = _service(request)
        selection = {"membership_revision": body.membership_revision, "loaded": body.loaded}
        prepared = await _invoke(service.prepare, container_id, package_id, matter_ref=matter, actor=actor, **selection)
        return await _invoke(service.publish_prepared, prepared, expected_digest=body.preparation_digest, actor=actor)

    @app.get("/api/intermediate/containers/{container_id}/publications/{publication_id}", tags=["intermediate"])
    async def read(container_id: str, publication_id: str, request: Request) -> dict[str, Any]:
        """Reopen exact saved records/input revisions after current owner/container access checks."""
        _, matter = _principal(request)
        service = _service(request)
        await _invoke(service.membership, container_id, None)
        return await _invoke(_record_store(service).read, publication_id, matter_ref=matter, container_ref=container_id)

    @app.get(
        "/api/intermediate/containers/{container_id}/publications/{publication_id}/works/{item_id}/{revision_id}/text",
        response_class=PlainTextResponse,
        tags=["intermediate"],
    )
    async def work_text(
        container_id: str, publication_id: str, item_id: str, revision_id: str, request: Request
    ) -> PlainTextResponse:
        """Open one complete exact saved work revision as plain text after current source authorization.

        Inputs: immutable publication/work/revision IDs. Output: full literal
        content, including its original Unicode and whitespace. Effects: reads
        only; no rewriting, release approval, original rename or evidence action.
        """
        saved = await read(container_id, publication_id, request)
        record = next(
            (
                value
                for value in saved["bundle"]["records"]
                if value["type"] == "draft_revision"
                and value["item_id"] == item_id
                and value["revision_id"] == revision_id
            ),
            None,
        )
        if record is None:
            raise HTTPException(404, "Exact work revision is not in this publication")
        return PlainTextResponse(
            record["payload"]["content"],
            headers={"Cache-Control": "private, no-store", "X-Content-SHA256": record["payload"]["content_sha256"]},
        )

    @app.get("/api/intermediate/containers/{container_id}/publications/{publication_id}/views", tags=["intermediate"])
    async def views(container_id: str, publication_id: str, request: Request) -> list[dict[str, Any]]:
        """Render eight scoped living views from the exact verified saved publication, without a model."""
        saved = await read(container_id, publication_id, request)
        return render_living_views(IntermediateBundle.model_validate(saved["bundle"]))

    @app.post("/api/intermediate/containers/{container_id}/publications/{publication_id}/impact", tags=["intermediate"])
    async def impact(
        container_id: str, publication_id: str, changed: list[RevisionRef], request: Request
    ) -> dict[str, Any]:
        """Trace exact dependent revisions in one authorized saved snapshot; never rewrite history."""
        if len(changed) > 100:
            raise HTTPException(422, "At most 100 changed revisions per bounded impact request")
        saved = await read(container_id, publication_id, request)
        return affected_revisions(
            IntermediateBundle.model_validate(saved["bundle"]),
            [ExternalObject.model_validate(x) for x in saved["external"]],
            changed,
        )

    @app.post(
        "/api/intermediate/containers/{container_id}/publications/{publication_id}/reviews", tags=["intermediate"]
    )
    async def review(container_id: str, publication_id: str, body: ReviewRequest, request: Request) -> dict[str, Any]:
        """Append an authenticated exact-revision source check; factual/evidence status stays separate."""
        actor, matter = _principal(request, owner_review=True)
        service = _service(request)
        await _invoke(service.membership, container_id, None)
        return await _invoke(
            _record_store(service).review,
            publication_id,
            matter_ref=matter,
            container_ref=container_id,
            actor=actor,
            target=body.target,
            **body.model_dump(exclude={"target"}),
        )

    @app.post(
        "/api/intermediate/containers/{container_id}/publications/{publication_id}/reviews/read", tags=["intermediate"]
    )
    async def review_history(
        container_id: str, publication_id: str, body: ReviewReadRequest, request: Request
    ) -> dict[str, Any]:
        """Read source-review history after current signed-in container authorization.

        Inputs: exact published record revision and cursor. Output: immutable
        actor-bound supersession history. Effects: reads only; no factual change.
        """
        _, matter = _principal(request)
        service = _service(request)
        await _invoke(service.membership, container_id, None)
        return await _invoke(
            _record_store(service).read_reviews,
            publication_id,
            body.target,
            matter_ref=matter,
            container_ref=container_id,
            after_sequence=body.after_sequence,
        )
