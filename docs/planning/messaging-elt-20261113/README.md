# Messaging ELT: findings and implementation handoff

Request: Matt, 2026-11-13 23:41 EST. Review continued into 2026-11-14.
Author/reviewer: Codex `/root`, chat `01a1d85b-8b47-7d32-a416-caf74990e1bc`; self-review with tool evidence.

## Result

Detectors and working containers are separated in current source and the live database. A phone-export detector bug prevented its own whole-file suggestions from being adopted. That bounded correction is implemented and verified in the existing VPS devbox. **It is not deployed.** The complete human-messaging pipeline is not yet established as working.

| Finding | Evidence and practical consequence |
|---|---|
| Detection suggests; it does not create/adopt | `workspace.py:1070` writes candidate `cs_*` tables; `membership.py:203` creates a working container separately; adoption checks whole files at line 399. Real embedded-engine tests exercise scan, create, adopt, reconnect and database refusals. |
| Live working/candidate separation is present | Read-only `container_studio/workspace` inspection: 1 working container, 1 adopted package, 92 candidate containers, 1,618 candidate packages; invalid owners and missing adoption revisions both 0. The 93 `cs_container` storage heads include the one working head; the initial unfiltered count was corrected. |
| Phone ZIP suggestions were unadoptable | `detectors/phone.py` previously emitted ZIP entries as additional members with internal pointers. Adoption rejected them with `whole_files_required`. Baseline: 61 passed, 2 failed. Corrected: 63 passed. |
| Current source does not make old candidates current | Live human-conversation candidates with internal member pointers: 563 XML, 51 JSON, 5 multi-representation. There are also 227 call-log and 38 Snap-activity candidates with pointers. Counts establish shape, not age or migration history. They need scoped review/fresh detection before attempted adoption; preserve current membership and originals. |
| Unity registration is real; row completeness remains open | GET `casevault.index.files`: HTTP 200, EXTERNAL DELTA, `s3://salem-data/propria/unity/files`. Its 16 columns are in the JSON receipt. This is metadata registration, not a complete file/copy/version reconciliation. |
| Some Studio discovery readers still use retired `si` | `api.py:483,684,741` instantiates `SuperindexCatalog`; `catalog.py:215` queries `si.si_catalog_current`. Do not describe these readers as the completed Unity cutover. |
| Recognition is ahead of parser routing | `engine/packageprocess/routes.go:89` routes SMS XML to SBV, supported Messenger JSON/HTML and transcript grammars to DuckDB. Calls, several iMessage formats, archives and media remain unrouted/deferred; Snapchat has no dedicated entry. |
| Entity extraction still has an old data reader | `server/tools/extractors/entity_events/pages.py:57` reads PostgreSQL `context.normalized_record_identity`. Current records belong in SurrealDB; redirect the extractor to the exact existing ContextStore generation, retaining its span/page contract. |
| Existing analysis contracts should be reused | `server/contracts/intermediate_graph.py` already has observations, annotations, pattern hypotheses, coverage and immutable references. `server/analysis/intermediate/loaded.py` adapts retained generations. These source files do not establish deployed messaging acceptance. |
| Streaming requirement still conflicts with a processing path | `deploy/duckdb-elt/server.py:120` writes received source bytes to a disk staging file, then quarantines that directory. That conflicts with the current no-server-disk-staging owner rule. No extraction was started in this audit. |

The only live adopted package returned by the document APIs is `pkg_b0acbecdf0d6dcf6ec5f3edd`, kind `ai_conversation`, in `chatgpt` container `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`, membership revision 5. Human messaging is not adopted there. This task did not create a messaging container, select case sources, rescan the vault or start case processing.

## Corrected brief

Research and verify the existing messaging ELT flow. Discover files with existing vectors and filename/path search; make reviewable whole-file package suggestions. Matt creates the working container and adopts complete packages. Independently allow consolidation into its B2 vault and processing through the existing DuckDB connector, native parsers and Go/Temporal Activities. Publish native and normalized records with exact source/version/generation identity, then recover people, stated events and timelines. Add versioned tags and expressed-affect candidates with source spans; reserve new behavioral/mood interpretations for the appropriate analysis operation. Retain contrary readings, correction history and a navigable path to the full original conversation.

Prompt Perfect was selected but exposes no tool or installed skill in this session. This explicit brief supplies the clarification without claiming that plugin ran. Database Design's installed skill is PostgreSQL-specific; apply it to journals only. It does not override the owner's SurrealDB data-store decision.

## Files and next execution

- [BUILD_GUIDE.md](BUILD_GUIDE.md): intended flow and integration ownership.
- [STACK.md](STACK.md): retained components, verified versions and research.
- [SPLIT.md](SPLIT.md): frontend/backend contract and independent responsibilities.
- [DATA-CONTRACT.md](DATA-CONTRACT.md): identity, normalization, index and affect requirements.
- [DEDUPLICATION.md](DEDUPLICATION.md): shared content, canonical messages and separate phone/export observations; current runtime gap.
- [VIEWER-AUDIT.md](VIEWER-AUDIT.md): actual SBV frontend ports, current canonical reader, donor gaps and live rendering limits.
- [GOTCHAS.md](GOTCHAS.md): concrete failure modes.
- [GAPS-CONTAINER-MODEL-20261114.md](GAPS-CONTAINER-MODEL-20261114.md): **current gap register** — container model, extraction transport, process journaling; supersedes the S4/A1 entries in `GOTCHAS.md` where marked.
- [PHASES.md](PHASES.md) and [PROMPTS.md](PROMPTS.md): ordered work and observable exits.
- [SCAFFOLD-AUDIT.md](SCAFFOLD-AUDIT.md): existing-repository integration delta; no replacement app.
- [TOOL-CATALOG.md](TOOL-CATALOG.md): existing services and access boundaries.
- [VERIFICATION.md](VERIFICATION.md): exact source, commands, results and limits.
- [SESSION-TASKS.md](SESSION-TASKS.md): current session task status.

The adopted-package bridge, Catalog tree and intermediate integration remain owned by chat `01a1d71f-b81f-7323-a5de-8ac1208226d4` (Engram `conv_X-QQmtKiywxvEYoU5v0vB`). This handoff does not reassign or overwrite that work. Shared messaging record: `conv_GRzCzTMBMHEj0ReRLRUF4`. No new subagents or chats were dispatched.

## Provenance and history coverage

Current authority: `docs/OWNER-RULES.md`, root/module instructions, `docs/DONORS.md`, ADR-0101 with its stated supersessions, and full relevant Engram conversations (filing convention `conv_YpcMrCPvDxf07nbSPrHiy`, current bridge handoff above, AI-container ruling `conv__x6_T-HIfBqUvDXzeweEU`, dictionary review `conv_KNyVtgMK_yxg2AAzuDvHi`). The dictionary review's cautions are agent analysis, not new owner instructions.

Docstore related updates and the historical CS0 receipt were read through the connector. CS0 is dated, unverified history and is superseded where current owner rules/source differ. Hosted plugin wrappers initially returned internal errors; native Docstore and memsearch calls worked. The reconciliation adapter for Codex/Claude/CNF/remember returned `Propria reconciliation adapter is unavailable`; no comprehensive week-of-session retrieval is claimed. Injected CNF/remember context was considered. `/read-memories` instructions were read; its local DuckDB execution was not run under the VPS-only rule. Semantic code search failed due to missing embedding credentials; structural search returned a stale index, so current source was inspected directly. No history/index rebuild was triggered.
