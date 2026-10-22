# U04 package-host read integration

Byline: Codex, 2026-10-21. This records the owned composition and exact unresolved transport boundary. Verification results are recorded separately.

## Committed siblings inspected

The package workspace and its missing dependencies come from f3f92aeff1d0ea323fd09cd751903365a27ce926. That peer has unrelated dirty operation/progress edits; none were copied. The backend package service/runtime at 5ccd35c25 reads registered source packages and extracted sections using the existing Go endpoints. Its peer has dirty workflow/worker changes; none were copied or changed. Exact imported paths and original hashes are in DEPENDENCIES.json.

The existing BFF call is GET /api/context/packages/{handle}?section={section}&cursor={cursor}, with same-origin credentials and AbortSignal. Its ContextPackageSnapshot includes source/package/version references, sections, items, native source_refs and capabilities. That implemented response has no portable master pin, retained-manifest loader or retained asset-byte capability. Its workflow handle is not a portable master ID. Adding a guessed B2 destination, URL or workflow mapping would contradict those source contracts, so no such backend adapter was written.

## Implemented composition

ReadPage now accepts the existing package query parameter and uses ContextPackageWorkspace. A retention owner may supply resolveAiPackage(handle), returning AiPackageReadBinding for an actually mapped package. This optional composition seam is explicitly injected; the default production page has no resolver yet. The tested story mounts the actual ReadPage with a synthetic resolver and the actual package query client.

AiPackageReadBinding carries the exact master_id/generation, existing abortable LoadAiMaster, optional readAssetBytes(asset, pin, signal), and existing owned review/source/result callbacks. sourceForItem(item) returns U09 portable-ai-source/v1 only when an authoritative mapping exists. U09 3958189107988a9ac7500412187f201489e941ce validates native_components independently of retained content-block Unicode offsets. Old ai-topic-source/v1 turn ranges cannot be converted by this host.

Opening a reader keeps the package result editor mounted and hides it. Returning restores the invoking control and document scroll; editor drafts, selected item, section and inner scroll survive. The retained-source action renders independently of package-query success. Reader retry rereads the same pin, and changing the package/pin resets the host session. Existing review mutations stay in the imported editor and its existing writer; this work adds no review/mark store, source mutation, extraction dispatch or three-tool API. U10 owns overlay integration.

## Archive and contributions

The u04-archive-master.json fixture is an actual files.load_context read from U03's retained synthetic five-member demonstration at 4d94327c38588cafac275b86420acdbc24536ece. READ-ARCHIVE.py records the exact read. Five archive.member units plus archive.metadata stay separate from chat.node/chat.message. All source refs, metadata, byte occurrences, inventory and coverage are preserved. The package profile uses Package members and member paging, never a conversation-branch selector or message-finding adapter. Missing byte reads and unresolved occurrences remain visible while sibling content remains readable.

Package retention integrity, interpreted conversation completeness and attachment binding are distinct. No local byte hash, filename or text-similarity comparison produces Already included / Adds content / Has differences / Possible match. renderSourceContribution(source, pin) is a reader-owned presentation slot for U03's authoritative decision and source/version/locator evidence. Without a supplied decision it explicitly reports that contribution comparison has not been supplied and still displays every recorded coverage row. U03 crossformat.py/native-profile changes were uncommitted at inspection and were not imported. Their eventual source decision/result contract remains a peer dependency. Native JSON, rendered HTML/Markdown and OCR/PDF locators must remain distinct; no exact phrase claim is derived from a native_component mapping.

## Still required for product readiness

- U01/retention owner: an authorized package-handle-to-master-generation resolver and master/asset read transport, with unavailable/retry behavior and exact returned pins. Loads return U03's {manifest, units, inventory, coverage, readIssues, relations?, annotations?} or strict {manifest, records}; asset reads return original Blob bytes for the supplied asset/pin. No extraction success prerequisite.
- U03: committed authoritative cross-format contribution decisions, complete native/rendered/OCR locators, decode/binding observations and separate scoped integrity/completeness results. The host must not infer these from a legacy package snapshot.
- U10: persistent attributed overlays and save/reopen through its owned API, then composition into existing reader callbacks.
- U04: full RAGFlow chunk/result-inspection adoption remains open. TxtPreviewer is a completed bounded donor adoption; importing the existing package section editor does not close the donor application scope.
- Parent: final routing/backend assembly, coordinated deployment and representative live verification. This increment uses synthetic VPS browser journeys, not real-source or owner acceptance.

No real case writes, provider processing, indexing, source quarantine, peer cleanup or deployment was performed.
