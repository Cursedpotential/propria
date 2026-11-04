# Handoff: simple narrative context import

Byline: Codex · 21 October 2026. Scope: implementation-ready planning and gap identification requested by the owner. 


























Status: **plan delivered; implementation, deployment and platform acceptance remain open**. This handoff does not start a builder, retry production imports, change B2 placement or supersede another active lane.

## Requested behavior

Let the owner paste a story, upload text/Markdown, or select an existing Case Vault document in Intake and import it into Probata as immediately usable, searchable context. Optional originals and uncertain facts/dates are metadata, not prerequisites. Preserve user/AI/mixed attribution, allegations, research questions and available lineage. No evidence admission, custody workflow, new case identity or obligatory deep analysis is part of this action.

The complete scoped package is in [PLAN.md](../../../../../docs/planning/narrative-context-import-20261021/PLAN.md), [GAPS.md](../../../../../docs/planning/narrative-context-import-20261021/GAPS.md) and [ACCEPTANCE.md](../../../../../docs/planning/narrative-context-import-20261021/ACCEPTANCE.md). Read these together with the current root rules and [Workbench owner handoff](../../../../../docs/planning/workbench-rebuild-20261018/HANDOFF-CURRENT.md). The latter has October 21 dispatch/recovery amendments and an owner limit of five active module chats. This package is a scoped supplement, not a replacement of R1 or the module-first dispatch.

## Proven failure and route gap

The deployed `POST /v1/ingest/path` was tried for seven prepared documents totaling 101,020 bytes. All seven failed HTTP 422 at the retired Python chunk writer H-04/D-116. Receipts report 0 content records, 0 chunks and skipped Weaviate publication; seven artifact/hash registrations preceded the failure. Parser selection was `transcripts.markdown`. Do not retry this unchanged route or treat these attempts as having no side effects.

The current Go context starter exists at `/reference-import/context/sources`; the workflow's generic format path returns `needs_parser` after registration. Workbench's `/api/context/sources` union supports AI/SMS shapes only. Intake has catalog/search surfaces but no verified generic selected-document dispatch; actual lookup of the research document returned `not_yet_indexed`. See gap evidence for the distinction between live failure and local-source inspection.

## First implementation assignment

**Before writing code, confirm this brief against the code. If what you find contradicts it, stop and report instead of proceeding.** Inspect current ownership and revisions first; the shared checkout has other sessions' work. Coordinate the existing Probata and Intake owners, preserve the module chat cap, and follow current root/module instructions for checkout, staging and deployment. No automatic new worktree/chat or deployment is directed by this document. Corrections come from the assigning parent/owner; retained failure reports are evidence, not newer authority.

1. Map exact existing source-version/body/locator contracts and seven legacy artifact identities (N0). Confirm configured real matter/court-case identity instead of minting or assuming `primary` is sufficient. Select the reusable document chunk/publication seam rather than forcing documents into human message windows.
2. Implement the smallest complete backend path (N1): narrative input to retained text, explicit document parsing, source-grounded chunks, existing Weaviate publication, verification and durable per-stage recovery through Go/Temporal.
3. Integrate Sources paste/upload and Intake selected-object import (N2) with the same source contract and truthful status. Extend existing donor-based UI/reader components. Fix B2 catalog locator handling and prove scoped indexing cannot deactivate unrelated objects.
4. Prove synthetic cases first. Then, under the implementation/release lane's authority, reconcile and retry only the seven intended documents (N3), verify each body and searchable passage, and preserve links to failed receipts. Richer formats and deeper extraction are follow-on, not gates.

## Reuse map and suggested file ownership

| Owner responsibility | Existing seams to inspect and extend |
|---|---|
| Probata engine/API | `modules/engine/runtimeapi/context_source_api.go`; `modules/engine/proffer/context_first.go`; existing source-specific registration, reader, storage, chunk/publish/verify Activities and tests as inspection candidates. Compatibility with generic narrative bodies is unverified: identify reusable seams and implement missing bounded Activities. New document adapter must use compatible source-version/locator contracts. |
| Legacy ingress compatibility | `server/api/ingest_routes.py`; `server/contracts/ingest.py`; `server/proffer/service.py`; `server/proffer/query.py`. Delegate the supported context path or clearly retire it before side effects; do not revive Python chunk storage. |
| Workbench integration | `modules/workbench/api/app/runtime/context_sources.py`; current Sources/import/read/Activity surfaces owned by the active rebuild lane. Inspect current donor assignments before custom controls. |
| Consignatio/Intake | `modules/Consignatio/Intake/backend/src/casebible_index/{api,search,pipeline,weaviate_target}.py` and the existing frontend `intake-backend.ts` adapter. Source/object/version resolution, selected dispatch and non-destructive incremental indexing. |

Probata paths in this table are relative to `modules/Probata/probata/`; Consignatio paths are relative to the monorepo. Ownership is a proposed responsibility split, not an agent dispatch or exclusive lock. Agree exact touched paths with current owners before edits.

## Private acceptance evidence

Private workspace root: `C:/Users/matts/.codex/.chatgpt-projects/g-p-6971ce4671e881918fad1404ed4cda3a/reports/case-breakdown-20261020/`.

- `PLATFORM-INGEST-STATUS.md`: full observed platform status and intended canonical home.
- `receipt-00.json` through `receipt-06.json`: per-item failed receipt, artifact ID, selected parser, source coordinates and side effects. First receipt: `01a15e28-818e-7291-99f0-1bacd1caec54`; first artifact: `01a15e28-83e5-74f7-9477-a396233a74c0`.
- `placement-receipt.json`, `server-receipts/`, `casebible-catalog-verification.json`: B2 bytes/version and catalog evidence.
- `synchronization-receipt.json`: distinct store outcomes. B2/catalog/memory success is not platform success.

The Case Vault packet entry remains `CaseManagement/work-product/salem-kinzel-case-breakdown-20261020-index.md` under `b2://salem-data/consignatio/casevault/`. Do not publish `context-payload.json`, private narratives, secrets or real-case fixtures into engineering Git, Docstore architecture indexes or image layers. Stored remote staged files are retained; do not delete or broadly replay them.

## Completion and reporting

Complete A01–A15 with actual deployed reader/search/browser evidence and exact per-item receipts. Report implemented, tested, deployed, retained, indexed and user-accepted states separately. A source registration or `chunks=[]` workaround alone is incomplete. Retrying search must not duplicate source creation; correcting the body must retain old versions. Preserve failed history and unrelated corpus membership. No permanent deletion or host-machine restart action is authorized.

Engineering delivery/write readback is recorded beside the plan in `DELIVERY-RECEIPT.json`. That receipt verifies these planning documents only; it cannot certify narrative ingestion. The current casework stores and their prior receipts remain authoritative for their own outcomes.
