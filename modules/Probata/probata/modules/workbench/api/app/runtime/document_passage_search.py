"""Expose actor-bound document passage reads without ingestion or evidence actions.

Inputs: actual workflow and keyword. Outputs: verified source-linked passages.
Effects: existing authenticated Go document read then bounded index read.
Choose within-document search; no global document corpus identity is inferred.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, Request

from app.runtime.context_sources import context_document_text
from app.service.document_passage_search import document_binding, search
from app.service.imported import ImportedError

router = APIRouter()


@router.get("/documents/{workflow_id}/search")
async def document_search_endpoint(
    request: Request,
    workflow_id: Annotated[str, Path(min_length=1, max_length=160)],
    q: Annotated[str, Query(min_length=1, max_length=200)],
    source_version_ref: Annotated[
        str | None, Query(min_length=1, max_length=4096)
    ] = None,
    body_ref: Annotated[str | None, Query(min_length=1, max_length=4096)] = None,
    cursor: Annotated[str | None, Query(max_length=16000)] = None,
):
    """Search the document that the existing authenticated reader authorizes.

    Inputs: real workflow, keyword and optional bound cursor. Output: exact
    passages. Effects: authenticated Go GET and one Weaviate read. Actor failures
    stop before index access; the browser cannot supply an arbitrary body/path.
    """
    document = await context_document_text(workflow_id, request)
    try:
        binding = document_binding(document, workflow_id)
        if (
            source_version_ref is not None
            and source_version_ref != binding["source_version_ref"]
        ) or (body_ref is not None and body_ref != binding["body_ref"]):
            raise ImportedError(
                "The retained document changed. Reopen its exact source before searching again.",
                409,
            )
        return await search(document, workflow_id, q, cursor=cursor)
    except ImportedError as error:
        raise HTTPException(status_code=error.status, detail=error.message) from None
