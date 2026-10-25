# U01 actual retained producer association boundary — 25 October 2026

Byline: Codex · GPT-6 · U01 `01a157d2-5171-7b52-87b0-ff6f6f19991c`. Parent `01a13a49-2627-7e40-809e-7d71d43177b6` retains integration/release ownership.

Parent independently accepted the bounded registry commit `6e4ae32ba7e54ff0309effab22d8e2db11379509` and asked U01 to trace an actual producer association to an issued document unit before adding a trusted RegisterResult invocation. Source inspection establishes that this association is absent in the current producer contracts. This is a concrete integration gap, not permission to cast portable master coordinates into document identity.

## Actual callsites and missing linkage

Paths below are relative to `modules/Probata/probata/` and are pinned by the adjacent verification receipt.

- `modules/engine/extraction/flow/retained_workflow.go:retainedRequestWorkflow` schedules `spec.RetainedActivity`, validates the returned `RetainedPageResult`, then appends that metadata to `Progress.RetainedResults`. The nearest valid future registration location is after validated result retrieval, but only after source authority and a selected collection/unit revision have been bound before scheduling. Neither is currently present in the retained selection.
- `modules/engine/extraction/flow/conversation.go:RequestInput` has Actor and canonical case coordinates upstream. `RetainedSelection` contains only selection ID, portable source coordinates and native unit IDs. `RetainedPageRequest` contains mode/request/source/extractor/unit IDs. Actor, registered document UUID/receipt, issued UnitID/revision and collection ID/revision do not travel into this producer request or result. Merely adding JSON fields would not create the missing mapping.
- `server/analysis/retained_extraction.py:run_retained_page` opens an actual portable master under AI_MASTER_ROOT, verifies its manifest/generation, selects supported chat units and invokes the model-free Semantica page extractor. `_save` in `retained_result_io.py` commits the external result; `_read` reopens it; `_summary` emits the exact raw digest/length, producer/tool attribution, original portable source and counters. Full support/outcomes remain in the file. This is an AI portable source path, not a registered document extraction path.
- `modules/engine/activities/context_source_registration.go:RegisterContextSourceActivity` delegates actual source registration to the PostgreSQL writer and returns its UUID/receipt. `postgres/context_collection_units.go:verifyUnitRegistration` verifies that actual receipt and supported document registration before issuing an independent UnitID. This is the nearest implemented source-authority sibling; it cannot validate a portable master's opaque source references as document UUIDs.
- `modules/engine/proffer/context_document.go:contextDocumentWorkflow` carries registered document UUID, original workflow, body and generation references through context preparation/search stages. Its existing Python sibling `server/analysis/document_context.py:_save` emits document stage bundles, not a retained Semantica extractor result. It has no portable-master-to-issued-document-unit mapping. Different newer document producer source in another release baseline is not silently imported here.

An implementable document bridge needs an actual extractor Activity that consumes a server-resolved issued document UnitID/revision, its registered source version, decoded BodyRef and actual GenerationRef. Its retained output must preserve that same association, request/tool/profile identity and raw bytes. The workflow must carry the authenticated scope and exact selected collection revision; registration can then reopen membership and verify the actual producer file before calling trusted RegisterResult. This is a distinct document extractor input/adapter, not an alias for the portable AI source request.

Alternatively, a native AI association requires its source owner's actual portable master/native-unit-to-registered-source mapping and an appropriate native source-unit adapter. It must preserve original references and remain context-only. The current document adapter cannot supply it. No element/assertion identity, graph lane or normalized AI generation may be inferred from either option.

## Actual producer fixture proof

New `tests/test_retained_producer_association.py` runs the actual retained writer, real model-free Semantica extraction and bounded result opener against synthetic portable fixture files in the existing owned VPS runner. Four checks pass:

1. Actual returned digest/length match stored bytes; request source/selected native units and full support/outcomes survive. The reference-only receipt carries no synthetic body and no invented registered document/collection authority.
2. An injected `ConnectionError` at `_summary` occurs after the real immutable result was committed and reopened. Retrying returns the original receipt and bytes without calling the extractor again. This is an injected post-persistence return failure inside the actual Python producer, not a network/proxy failure or a database commit-loss test.
3. Reusing the operation with a changed selection or reading with a wrong digest fails, while the original exact retry still succeeds.
4. The actual portable Semantica page envelope fails both unsupported-profile adaptation and relabeling as `retained-window/v2`. Existing U12 graph-window compatibility does not make this envelope graph-ready.

No production code was added because the required association is absent. No fake registration call, public raw-registration route, graph mapping or graph write was added. No paid/provider call, production database/schema change, deployment, browser run or peer edit occurred. The previous registry release remains unchanged. Parent must route the missing document-extractor or native-source mapping seam before U01 can complete an authentic RegisterResult bridge.

## Evidence and publication

See `u01-producer-association-20261025/verification.json`, `tests.txt` and the reproduction script. The source verification compares the actual server inventory with raw committed Git blobs; it reuses the full 4,357-file manifest in the earlier collection receipt and adds the new producer fixture. Exact new source commit and comparison counts are recorded there.

Docstore remained unavailable in the immediately preceding governed related-update/handoff calls (403/native HTTPStatusError); no publication, readback or index success is inferred. This gap and passing fixture are delivered directly to the authorized parent for coordination. Existing context use and search are unaffected.
