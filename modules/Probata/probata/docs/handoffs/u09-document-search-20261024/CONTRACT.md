# U09 narrative passage search and exact source return — 2026-10-24

Byline: Codex / U09 (`01a157d8-9bcf-7241-8b1e-e175afcdb246`).
Source increment with synthetic server verification; no deployment or acceptance claim.
Parent `01a13a49-2627-7e40-809e-7d71d43177b6` remains sole integration/release writer.
Scope: `docs/planning/narrative-context-import-20261021/COORDINATION-20261024.md`
and parent/U01/U04 ownership clarifications. All prior vector-map work is preserved.

## Actual operator journey

U04's real full-document reader offers **Search this document**, carrying the
authenticated current workflow, returned source version and retained-body ref.
The mobile Search surface recognizes that document corpus directly from its URL.
Its scope is one selected retained document; it does not invent global discovery
over an index that has no matter field. Human, AI and document search stay typed.

Find passages uses the actor-owned existing Go document reader first. The new
read-only BFF route is `GET /api/imported/documents/{workflow_id}/search` with
`q`, optional expected `source_version_ref`/`body_ref` and a bound cursor.
Actor denial or a changed opening pin stops before Weaviate. The service applies
source-version + `record_kind=document` + `extractor=document-context-v1` filters
before BM25, then checks each exact Unicode span against the complete body.
Wrong source/workflow/body, ambiguous provenance, stale text, invalid coordinates
or oversized responses fail explicitly. Pagination binds collection, current and
original source metadata, body, query and page size. It never reads a body path
supplied by the browser or interprets a request ID as a workflow/master ID.

Each result uses U04's actual `documentReadHref` contract to reopen the complete
source at a half-open Unicode-codepoint passage. Mode is preserved. The typed
reader rejects changed version/body refs. Back to search carries the query,
source pins and selected result; focus and scroll restore to that result.
A cold reopen loads only the bounded pages needed to locate the selected result.
Source attribution stays visible without asserting that its claims are verified.

## Exact dependency and ownership tuple

U09 producer: `fba5c51a8026a5a07387ba70331751dc208d2cca` followed by corrected
`8726a08d47efad6a6d3fcb72310d15b99b5edd5b`. The first commit alone is provisional.
Its separate handoff is `../u09-document-v2-20261024/fix-2/CONTRACT.md` (50 tests).

U01 owns Go/history and the Python dataclass/eight wrappers/registration. Its
document v2 Go contract is `07033482a045f17efd16166e5674ca8fd13e92d7`; final paired
adapter/bridge commits are `851d47c914bd81fd8a48bf8955e8c9880bcc3a3a` and metadata
correction `e870c3c37ca84203fd69fd03313a277d0d8b345b`. U01 independently passed
17 Go top-level/44 including subtests with race detection and 12 Python adapter
tests. Its actual Go -> fixture -> dataclass -> eight wrappers -> producer
integration binds the corrected producer blobs in `paired-source.json`; losing
the verification acknowledgment then resumes only verify, preserving exact
Unicode body/source/generation, provider-ledger and publication hashes. This is
peer-owned synthetic evidence, separate from this search proof or live acceptance.

U04 reader/Sources dependency: `73ff277c2dde76f99d52c16cfdd23b0b272061af` on
`eb70bf75b2b4fbdb6d13569ca4d81647541677ad`. Its actual document client, reader,
Read route and Search link were used in the built SPA, not substitutes. The
combined server overlay is solely a test assembly; no peer source was merged
or staged in this worktree. `sources.json` records all 23 U04 dependency files,
their expected commit blobs and actual tested raw-byte hashes. Twenty files have
Windows archive CRLF conversion; all 23 match their commit after LF normalization.
The manifest preserves both raw and LF blob hashes instead of calling different
byte streams identical. The owned SearchView also has CRLF conversion; its Git
content is the recorded LF blob. All 15 owned working files match their tested
raw bytes. Receipts retain raw bytes explicitly through scoped Git attributes.

U09 owns only the four BFF additions/integration, three Search/client files,
the document browser test and synthetic Weaviate proof script in this increment.
No U01/U04 file was edited. Existing AI topics still lack an authoritative legacy
index-to-master generation mapping: that remains U01/retention's explicit gate.
This document source return does not fabricate that mapping or remove the gate.

## Verification

Synthetic VPS task `/home/kasm-user/wb-u09-narrative-20261024` on the existing
devbox at `100.91.190.107`; no Windows browser or heavy desktop work.

| Check | Result and literal receipt |
| --- | --- |
| BFF document/AI/reader contracts | 53 passed; `api-tests.txt` (two existing FastAPI lifespan warnings). Actor headers/read-first denial, prefilters, exact Unicode spans, original/current workflow distinction, version/body rejection and scoped cursors. |
| Python quality | Ruff 0.14.1 check passes for five owned Python files; format check passes for four new files. Existing `imported.py` has only two integration lines and retains its prior formatting. `api-ruff.txt`. |
| Real Weaviate transport | Existing HTTP service, isolated `WbU09Narrative20261024R1`. All eight real producer stages publish ten complete synthetic chunks with injected fixed vectors, then actual BFF domain search resolves exact beginning/end spans. Three foreign/incompatible sentinels excluded and unchanged. Zero external model calls. `weaviate.json` / `weaviate.txt`. |
| Actual SPA / U04 reader | Two widths, 1280 and 390: full source -> Search link -> passages -> real full reader -> exact selection return/cold reopen. Actual Enter activation, read retry, stale version/body and stale search409. Every browser API request GET only. `browser.txt`. |
| Existing donor-map regression | Both widths pass actual regl lasso, inspection, neighbors and human handoff. `map-regression.txt`. |
| Build, lint, web smoke, Storybook | Build passes, lint zero errors/25 existing warnings, smoke 293 pass/zero fail/ten skipped, Storybook build passes. Named literal logs retained. |

Fixed-vector synthetic proof establishes exact transport/scope and source return,
not semantic ranking quality. Browser HTTP fixtures test the actual built client
and reader; actor authorization and real Weaviate are separately tested above.
No live starter/worker release, real narrative import, owner corpus, paid model,
canonical mutation, evidence promotion, push, merge or deployment occurred here.
Screenshots are synthetic and retained privately in the owned VPS task/desktop
Temp; they are not committed or treated as evidence material.

## Parent release configuration and next action

The parent assembles this increment with the pinned U04 reader and matching
U01/producer tuple. BFF `CONTEXT_SEARCH_DOCUMENT_COLLECTION` must be explicitly
the existing intended document collection; its `IMPORTED_WEAVIATE_URL` and the
producer's Weaviate target must agree. Do not create a guessed production class.
The actor-bound Go document route, existing upload origin where used, configured
model routes and shared retained-text mount must be available to the matching
starter/worker images. Retained body reads remain independent of optional status.

Parent-owned release validation must use the actual deployed source tuple and
existing governed deployment workflow, then repeat the authorized source-return
journey and independent source/version/index readback. Rollback uses prior images
and configuration while preserving source generations, provider journals and all
index objects. No delete/cleanup or held Context_Files/private retry is authorized
by this handoff. Deployment, indexing, product acceptance and owner acceptance
remain separate states.

Docstore discovery succeeded, related-update retrieval returned HTTP403, and
governed handoff write returned `Native Docstore unavailable: HTTPStatusError`.
No remote handoff ID/readback or indexing is claimed. Local source/receipt files
are preserved for the parent to deliver when supported Docstore access works;
no raw database bypass and no prior same-domain handoff supersession occurred.
