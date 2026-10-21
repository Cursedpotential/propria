# U09: first read-only topic search increment

Byline: Codex, 21 October 2026. Author: this U09 session. Judge: same session,
strict self-review against tool-produced API, build and browser evidence.

## Delivery and state

Branch `codex/wb-context-search-20261020`, worktree
`E:/AI_Workspace/Projects/Propria/_worktrees/wb-context-search-20261020`.
Base `origin/main` 7d9727a46b3ece1f3dbee31991f3942f636eb042, independently
matched against GitHub refs/heads/main on 21 October before creation.

Implemented a bounded, read-only vertical increment in the actual `/m/search`
application path:

- Separate AI-topic and human-message corpus controls.
- Existing `AiChatChunks20261002` keyword reads, with service and source-version
  filters applied before ranking and independently checked on readback.
- Snippets, source location/version, index-conversation digest and turn range in
  an accessible details inspector. Missing source ranges remain searchable.
- Query/filter/case/collection/page-size-bound continuation; no claimed snapshot
  isolation. Offset window is bounded; repeated object IDs are collapsed while
  distinct objects with the same text remain distinct.
- `Find in human messages` transfers an editable 200-character draft; it does not
  submit until the owner reviews and searches. Human search opts into a filter
  for the existing native human corpus or legacy human conversation/call kinds;
  AI native passages are rejected before any PG source mapping.
- Versioned `AiTopicSource` / `OpenAiTopicSource` callback exported from
  `modules/workbench/web/src/lib/ai-topic-search-client.ts` for U04. It explicitly
  identifies an **indexed turn range**, not an exact phrase location or master.
  Standalone search inspection works without U04. The current `/m/search` host
  has no range opener attached and says so; no guessed route is enabled.

This is **implemented and fixture-tested**, not complete U09, production deployed,
real-index accepted, master-integrated, indexed or owner-accepted. No real corpus
was reindexed or mutated. No SQL/schema, evidence admission, extraction, model
calls, graph changes or held Context_Files work ran.

## Reconciliation findings

The four dispatch worktrees were read without mutation:

| Preserved tree | SHA | Dirty state at inspection | Disposition |
|---|---|---|---|
| ai-chat-topic-chunks-20261002 | ba2985f5d8305fb7af906ba84cafb43c0a6c1d60 | dirty, including untracked topic package | Reuse its declared collection/property vocabulary for reads only; retain original implementation |
| ai-scoped-retrieval-20261007 | 10ebce73a3d9d89b599d327af01d35fe009ec7ed | clean | Reuse principle of pre-ranking scope and independent readback; do not require normalized AI generation/verification pins |
| ai-chat-human-search-20261007 | e3bb8d39af5877f280bf1d3ae3ae02ebba12aec9 | dirty | Preserve native source-open/legacy thread distinction already in origin/main; do not copy unrelated reader changes |
| ai-segment-20261016 | d7062f6665c48454175411aedd1b71f4eff2ce23 | clean | Retain as segmentation reference; paid topic segmentation and writer reconciliation are outside this read-only increment |

Also inspected `ai-search-runtime-20261015` at
afbd4cf8d726d021a12e47159ab61bd5d4f30300 as a reference to native-corpus
inspection. No whole-lane cherry-pick or worktree retirement occurred.

The October 2 topic schema lacks master-generation, branch and per-turn character
mapping. Its `conversation_digest` is not relabeled as a master generation.
The older scoped AI reader's mandatory normalized AI generation is inconsistent
with the current master-first contract. That conflicting change is stopped;
the independent read-only inspector is the implemented increment.

Decision preflight: root/router, current shared COMMON-BRIEF, U09 brief,
HANDOFF-CURRENT, MODULE-FIRST-DELIVERY, reconciliation/ledger, applicable Workbench
instructions, memory registry and memsearch were read. The VIP Docstore read
returned HTTP 409; the existing Propria connector successfully returned related
updates and full `document:yjqp2psipyiv1nl1wkz5` (October 6 proposed plan), checked
against the newer October 19/20 shared package. This is not a complete Codex/
Claude/CNF history reconstruction. No new hosted documentation delivery is claimed.

## Donor provenance and disposition

Primary repository metadata and READMEs were read through GitHub's API on 21 October.
No third-party runtime code was copied or installed by this increment.

| Donor | Revision / license | Use |
|---|---|---|
| [D001 chunklet-py](https://github.com/speedyk-005/chunklet-py/tree/683a35d09ef5a310ff81f5a13969fdd13cc60ed7) | 683a35d09ef5a310ff81f5a13969fdd13cc60ed7 / MIT | Comparison only; no replacement for selected Chonkie path |
| [D007 Weavit UI](https://github.com/XenoraAI/weavit-ui/tree/98eb44474fda494c9fb1ac595bc4113e74bfce39) | 98eb44474fda494c9fb1ac595bc4113e74bfce39 / Apache-2.0 | Adapt the property/metadata inspection pattern to existing React details primitives; no desktop administration or write controls |
| [D008 turbopuffer-gui](https://github.com/MrPeker/turbopuffer-gui/tree/395c98f3b435327cb99254aa164cc874650f6e23) | 395c98f3b435327cb99254aa164cc874650f6e23 / MIT | Adapt filtered document-explorer pattern only; no Turbopuffer store, Electron transport or disabled browser security |

Existing Chonkie/Weaviate contracts are preserved via the predecessor source files,
not upgraded from a README or stale version label. React/Vite, TanStack Query and
existing button/state primitives remain the application runtime.

## Verification

All heavy builds/browser work ran in the existing ovh-files devbox, task directory
`/home/kasm-user/wb-u09-20261021`. Isolated uv and npm caches avoided modifying
root-owned shared caches. Test storage and browser profiles remain retained;
the browser profiles are under that task's `to_be_deleted` path.

| Check | Evidence / result |
|---|---|
| Focused API | 21 tests passed: new topic read/scope/cursor/retry/locator checks plus existing imported chunk search tests. Isolated uv environment, `pytest --noconftest`; app-wide startup/conftest is not claimed. |
| Python new files | Ruff check and formatting pass |
| Frontend lint | Exit 0; 25 pre-existing warnings, no errors |
| Production build | TypeScript and Vite build pass; existing bundle-size warning retained |
| Storybook build | Pass; source range / incomplete locator / opening failure specimens compile |
| VPS browser | 2 passed at 1280px and 390px; actual built SPA, synthetic APIs only. Error/retry, filter request, inspection, paging with repeated identical text, no horizontal overflow, summary keyboard focus, editable human draft with no auto-query, human source link. |
| Full default smoke | Pass: 217 cases, 211 passed, 6 browser cases skipped, zero failures. `npm run smoke` includes the production build. The two U09 browser cases ran separately on VPS and passed. |

The newly added Python files, route and settings pass Ruff. A broader check of
the modified legacy imported-search module also reports its pre-existing UP031
percent-format query, independently confirmed in origin/main. That older query
format was retained; this is not a claim of a clean repository-wide Python lint.
Source/handoff whitespace checks pass. The committed raw stdout logs preserve
their original emitted whitespace; `git diff --check` across those logs reports
trailing whitespace in build/smoke output and blank final lines in lint/Storybook
output. Logs were not rewritten to make that check appear clean.

Initial failures were in verification setup: shared cache permissions, missing
pytest, omitted compose fixture in first source archive, and a browser fixture
that allowed automatic retry to recover before the error assertion. These were
corrected and rerun. A trailing CR after the gate wrapper printed all command
statuses but gave its shell exit 1; individual lint/build/Storybook logs and their
successful statuses are retained separately.

Self-review attacks: another-case/type/service/version object must fail closed;
a cursor from another query/filter must reject without I/O; equal text at distinct
turns must survive. These have executable tests. A missing range cannot enable
opening, and absent master/branch mapping cannot be advertised as exact opening.

Independent read-only review (`u09_review`, GPT-6-Luna) found one P2 in human
search: a later-page failure hid already loaded results. The parent validated
and fixed it, added paging-specific recovery, and extended both browser journeys
to retain the first human result through failure and append the second after
retry. The reviewer read back the final source and confirmed that finding
resolved. No P1 or second evidenced P2 was reported within this bounded scope.

## Remaining work and dependency requests

1. U03 must supply a verified composition/master locator mapping from retained
   topic/source spans to exact generation, branch, turn and character/JSON-pointer
   locations, plus affected-component invalidation references. Do not invent
   another master schema or require PG AI message bodies.
2. Once mapped, add master-aware phrase opening and verified representation
   overlap collapse. Keep real repeated turns, conflicting versions and separate
   conversations. Object-ID collapse here does not prove export consolidation.
3. Reconcile the retained Chonkie/topic/segment **writer** adapters against U03,
   then prove controlled direct indexing without PG AI bodies, partial extraction
   searchability, unchanged replay and only-affected-chunk invalidation. No writer
   or fixture indexing proof is claimed by this read-only increment.
4. U04 can accept `OpenAiTopicSource` now for the existing indexed range, validating
   the exact version/digest before opening. Exact master opening requires item 1.
   Source opening failure is visible; the standalone host stays honest meanwhile.
5. Reconcile keyword/hybrid/vector reader capabilities and named-vector/model
   configuration with the current combined retriever before semantic search.
   This route is deliberately labeled keyword and performs no query embeddings.
6. Run isolated supported Weaviate write/readback and representative live-index/
   authenticated application acceptance under its own bounded authorization. The
   HTTP transport fixtures and built-SPA fixtures are not live-index acceptance.

The shared plan, dispatch register and adjacent owners' files were not edited.
Nothing was pushed, merged, deployed or permanently deleted.
