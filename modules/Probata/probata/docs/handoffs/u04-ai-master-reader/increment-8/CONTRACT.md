# U04 narrative Sources and typed reader — 24 October 2026

Byline: Codex · GPT-6. Parent owns assembly/release; U01 owns Go workflow/read metadata/recovery; U09 owns Python upload resolution and document processing/search. This increment extends 49fbc1c07 without replacing reader components in browser tests.

## Implemented source contract

Sources offers paste or original UTF-8 text/Markdown upload with explicit source kind, format, title and attribution. It calls the existing raw upload endpoint, preserves its actual acquisition_ref, then sends reference-only JSON to POST /api/context/sources. There is no placement, evidence admission or user hash requirement. Original uploaded bytes are preserved; pasted textarea text uses the browser's normal line endings. Metadata and returned references (never body text) are retained in session storage. A failed start preserves the uploaded source and reuses the same idempotency key on retry. The API now refuses Dev submission and recovery before upstream dispatch.

DocumentSourceRequest supports optional historical_source_version_id/source_sha256 for exact historical reconciliation. Historical UUID requires its supplied digest; ordinary new prose requires neither. Existing AI and human parser contracts remain distinct.

## Read and recovery contract

The actual Read route uses document_workflow, optional document_version, document_body_ref, document_start, document_end, document_quote and return_to. Offsets are half-open Unicode codepoints, not UTF-16. Exported documentReadHref/getRetainedDocument/DocumentLocation and DocumentReader are available for U09's actual search-return integration. A valid version and range are required for highlighting; invalid ranges preserve full text with an explicit error. Mismatched workflow/version/body references prevent displaying the wrong body. HTML-looking prose is text. Only bounded relative /m/search? return links are allowed.

GET /api/context/sources/workflows/{workflow_id}/document relays the actor-bound Go reader. Optional title, attribution, source_ref, source_workflow_id, run_id, pipeline_recipe, generation_ref and chunker_id follow U01's confirmed contract. Current workflow/run identify the attempt; source_workflow_id identifies the original. No metadata or generation is inferred when absent.

POST /api/context/sources/workflows/{workflow_id}/document/resume relays only {run_id,source_version_ref}, verified actor and a stable Idempotency-Key to Go's matching /reference-import route. The UI offers terminal partial/failed recovery with exact returned references; Go decides whether the retained stage prefix is safely resumable. Prepared/embedded provider-unknown or published-target-unpinned may correctly return409. The response {workflow_id,run_id} is the only new execution identity used. U01 independent Go resume dependency: f993bafa7.

Search publication is shown verified only with search_status=verified and verification_ref. Retention, processing completion, partial processing and verified search remain separate. Body reading remains independent from status retrieval.

## Assembly dependencies and limits

U09 must resolve the existing upload:// acquisition_ref through the retained upload service in the document Activity; it was unsupported in this worktree's Python identity/_source_bytes. U01 owns deployment of cold-reader metadata, source_workflow_id and current document pipeline/recovery wrappers. The parent must assemble the matching worker, Go starter, BFF and web changes with the retained-root read mount, then verify the actual authenticated upload→Temporal→search→cold-read path. Synthetic browser/HTTP checks do not prove that production path or owner acceptance.

The owner's latest A39/A40 clarification places source-grounded conflict reconciliation inside midpoint collection review. This source-entry/reader increment does not implement that collection persistence contract or create a competing writer. Required review contract: selected collection and source-version/locator references; separately attributed accounts and AI retellings; divergent date/place; reversible working interpretation with unresolved alternatives; saved readback/source-return. Broad Neo4j candidates and later exact selected Surreal work remain separate.

Docstore related retrieval returned403. These local receipts do not establish hosted storage or indexing. No production case write, paid model call, push, merge or deployment occurred.
