# Intake, dedicated DuckDB and SBV checkpoint - 2026-10-30

Owner asked to commit completed work and finish the attachment bridge. That bridge is committed and its actual HTTP handlers passed real hosted SurrealFS checks. The full Intake-to-search workflow still needs integration and acceptance. This document records that boundary; it is not a completed migration claim.

## Current owner contract

- One Intake workflow owns units, source membership, placement, processing and dataset selection. RAGFlow consumes those identities; it does not become a second source catalog.
- Fresh scope: `intake-probata-rebuild-20261029`. Newly enrolled units enter a fresh active catalog. Newly processed data feeds a fresh SurrealDB context/search projection. Legacy processing output remains reference material and must not automatically populate the rebuilt index. Owner reconfirmed this in this chat on 2026-10-30.
- Units are cataloged at Intake so placement, processing and verification can be tracked before searchable content exists. Preserve the same unit/source identity across these stages and distinguish each processing generation.
- The Go engine orchestrates operations through Temporal Activities. Dedicated DuckDB 2.0 transforms supported non-SMS inputs; SMS Backup & Restore XML retains the existing streaming SBV parser, including base64 attachment decoding. Do not substitute whole-file DuckDB XML or ElementTree parsing for SBV.
- Originals remain version-pinned B2 packages. Actual, normalized and derived payloads belong in hosted SurrealDB/SurrealFS. PostgreSQL journals process/metadata only. Existing Weaviate and Neo4j output must not become the new active index.
- Select a unit home, strip ancestors above the selected unit root, and preserve its internal hierarchy and companion membership. Preserve full original paths as provenance. A declared home is not proof of physical placement.
- Preserve all parsers, native fields, source locators, unknown fields, nulls, rejected records, unresolved companions and decode failures. Metadata enrichment and independent verification are workflow operations. Unknown metadata stays explicit; inferred metadata requires its source/basis/confidence.
- Use the shared SBV-derived message viewer for human and AI messages, retaining AI branches, tool calls and created works. AI chats remain context; evidence promotion is separate.

## Committed source

All listed work is pushed to the Propria monorepo remote. Integrate explicit commits; do not merge entire unrelated branch histories or copy dirty shared-checkout files.

| Branch | Focused commits | Result |
| --- | --- | --- |
| `codex/duckdb-service-operations-20261030` | `2b79183161312ded51be5170986f8e4e5475990f` | Retained human lexical and participant aggregation operations on the dedicated DuckDB transport. Capability only; this does not route SMS through DuckDB. |
| Same branch | `071137a3930846d20c49cc7aa050b7ce8a74ae4b` | New `investigation/attachments.py`: immutable chunk publication, verified completion, private binary/range reads and independent reference verification. This commit changes only that backend module. |
| `codex/duckdb-callers-r4-20261030` | `d571aa2dc676881b821acf4dc5ac1dec94ca3bce` | Non-SMS Go callers use the dedicated service with strict source/version, template and terminal-count checks. |
| Same branch | `01fa4f7b0e356dae207bcdf9b42363c55e9fd706` | Go SBV streaming extraction Activity and Surreal artifact sink; full `parseonly.Record` wire retention and bounded artifact transfer. |
| Same branch | `2e29c6072b53c042917afe14748b8fa9c5a14e67`, `94387bb94964bc06616bb488ae931e67189d2efc`, `14de95b46eeb84316eccc84db41b79b8c2d2e094` | New `investigation/sbv_context.py`: source-owned batch/completion routes and independent wire/binary-reference verification using the existing Proffer service token. |
| `codex/logical-units-20261030` | `e204f63ec84db0f545638e250194d237a238a34e`, `b6bef74dffd7beccf5041b016a546482889e692c`, `32ed699db9c215d269ad5e3ed39924857a58f755` | Unit read projection/UI, canonical declaration registration, Go registration workflow, boundary rules, revision validation and indexed exact-source resolver. Do not import baseline merge `efacd08a9` as a feature. |

Unit declaration and its read projection share `context_unit_catalog.payload_json`; `context_unit_source_lookup` indexes those references rather than becoming a second catalog. `GET /context/unit-catalog/{unit_id}` reopens the canonical declaration. `/resolve-source` returns resolved, unresolved or ambiguous results and preserves occurrence/version distinctions. Registration does not invent a processed generation or imply extraction.

## Deployed and verified

- Dedicated DuckDB app `6xjiaoeqy5czdag6dkltdixr` successfully deployed commit `2b79183161312ded51be5170986f8e4e5475990f` through deployment `1zsmaego2lwhjt7jiu4ukjrc`; resulting container `duckdb-elt-6xjiaoeqy5czdag6dkltdixr-20261030T173306` was healthy. Earlier failed fetch deployment `b4gnehebauptl1grlp9lolcp` was superseded by this successful retry.
- Real DuckDB 2.0 execution of the two retained SQL operations passed: participant aggregation retained all 13 columns; human lexical extraction retained the pinned source and decoded body. These direct engine checks are separate from served HTTP acceptance of the new operation endpoints.
- Earlier dedicated context deployment passed actual HTTP + Temporal extraction/verification for plain text and an eleven-row ChatGPT fixture. Exact native reconstruction, provider-version preservation and cold SurrealDB readback passed. The earlier receipt is `docs/planning/donor-reconciliation-20261029/SYNAPSE-DUCKDB2-DEPLOYMENT-20261030.md`. Its SMS template is retained compatibility material; current SMS dispatch must use SBV.
- Unit registration/resolution candidate checks used the existing hosted SurrealDB: actor scope, actual filtered count/keyset paging, retry/CAS conflicts, strict integer revisions, independent-file roots, 14-ancestor stripping, internal attachment paths, traversal rejection, missing-slot metadata and exact-source ambiguity all passed. The source-pin query plan used the intended index. Full Go registration and physical placement were not exercised.

## Attachment and native-record proof

Candidate routes were exercised through `httpx.ASGITransport` against the real existing hosted SurrealDB/SurrealFS, using the actual Proffer token. This proves actual handler/storage behavior; it does not establish public route deployment or Go/Temporal orchestration.

- A labeled synthetic binary of **2,097,408 bytes** was published in three one-MiB-or-smaller chunks and reopened byte-for-byte. SHA256: `ad4707187ce2c9c3d16909bd20eb1c440fa9d2717bff5b836db2d32f997da4d2`.
- A range spanning a chunk boundary returned the exact 17 requested bytes. An invalid range returned 416. Conflicting chunk retry returned 409; repeat publication was stable; wrong actor returned 404; wrong token returned 401.
- A new hosted connection independently reopened all binary chunks and recomputed the complete digest. SBV's verification wrapper additionally checked the exact source/generation selection, parent `element:2`, ordinal 0, typed locator and decoded byte length.
- Separate manually constructed native-record fixtures retained exact wire JSON, unknown fields and nested nulls. Independent verification recomputed wire JSON plus LF over every record. Wrong digest returned 409, conflicting propagated subjects 403, wrong token 401, and another actor could not target the unit.
- A decode-failure/rejected-record fixture remained `partial`, retaining failure counts and unresolved companion references. Completion never silently converted it to full success.
- These tests did **not** execute the Go XML/base64 decoder. They exercised publication of known decoded bytes plus native wire preservation. A full pinned-original SBV run remains necessary.

`attachments.py` uses a typed `surrealfs+chunks:///.../manifest.json` locator. Its SHA is the reconstructed binary SHA, not the manifest SHA. Source names never select write paths. Each artifact is streamed in fixed one-MiB chunks with a 16-GiB per-artifact bound and a bounded manifest; there is no whole-backup byte limit in the Go stream. Incomplete or conflicting artifacts do not receive a ready locator. Do not claim a multi-gigabyte benchmark from the bounded synthetic test.

Private reproducible checks and receipts are retained outside publication:

- `.local/synapse-deploy-20261030/live-attachment-bridge.py`
- `.local/synapse-deploy-20261030/attachment-bridge-proof.json`
- `_worktrees/duckdb-callers-20261030/.runtime/sbv-contract/verification-receipt.json`
- Existing VPS temporary scripts `/tmp/propria-sbv-live-wire-20261030.py` and `/tmp/propria-sbv-live-artifact-20261030.py`.

`go test ./dedicatedelt -count=1`, Python syntax/import and relevant `git diff --check` passed. Full postgres/worker compilation and the newly authored SBV Go tests remain unverified; heavy local compilation was stopped rather than claimed successful.

## Remaining integration, in upstream order

1. Integrate the canonical unit declaration registration and source resolver into the shared release. Mount the updated catalog router/activities and register Go `IntakeUnitWorkflow`; keep the existing matter/source identities and fresh enrollment scope.
2. Finish source-backed home selection and real Case Vault placement. Copy/verify the selected unit without its ancestors, preserve companions/internal paths and original provider-version provenance. Requested destination metadata alone is not completion. Do not permanently delete an original.
3. Mount `attachments.router` and `sbv_context.router` in the backend and include `sbv_context.ACTIVITIES` in the existing Python worker. Both HTTP routers use `require_context_service`, which accepts the existing Proffer token; do not substitute the unrelated workspace token.
4. Instantiate `superindex.NewSBVContextActivities(existingBackendURL, profferToken, existingDeriveScratchDir, humanObjectSourceOpener)` on the existing Go worker; register `Extract` as `sbv_extract_context_activity`. Schedule `sbv_verify_context_activity` after extraction in the Go-owned workflow. Pass references and receipts through Temporal, never whole XML/media payloads. Existing SMS PG compatibility branches are not the replacement path.
5. Integrate non-SMS dedicated caller commit `d571aa2dc` and compile the full worker. If the release already contains `postgres/elt_dedicated_templates.go`, retain exactly one `DedicatedELTTemplates` definition; compare exported SQL after CRLF-to-LF normalization.
6. Migrate the remaining participant/entity aggregation caller. The dedicated server operation is ready, but that caller is not migrated. SMS human lexical handling belongs on SBV output rather than a new whole-file DuckDB XML call.
7. Complete canonical Chonkie chunking, context metadata enrichment and actual Python AI entity/event extraction Activities. Current Synapse `build_snapshot` projects already grounded assertions; it is not a model extractor. Do not label these unfinished steps as executed.
8. Verify one complete source-backed Intake -> placement -> Go/Temporal extraction -> independent verification -> SurrealDB context/index -> shared message-reader journey, then verify browsing/filtering by category, platform, date, medium and device. Carry exact unit/source/version/generation through every query. Preserve all conversation/native/attachment fields and independent failures.

The dataset/RAGFlow chat `01a18cbf-0c73-7ad3-846f-5dcb4344ea1d` owns shared backend/Go-worker/starter/Workbench integration. This chat owns the dedicated DuckDB service and focused commits above. No competing shared app pins were changed. See that lane's `docs/handoffs/HANDOFF-2026-10-30-UNIFIED-INTAKE-RAGFLOW.md` for its current release receipts. SurrealKV cutover is deferred; do not pause or replace the shared database.

The unused `_worktrees/duckdb-upstream-integration-20261030` contains an unresolved baseline merge and must not be released or mistaken for finished implementation. Actual completed changes are preserved in the clean branches above. The main checkout and concurrent sessions' staged/dirty work were not overwritten or broadly staged.

Byline: Codex, 2026-10-30. Owner decisions, source readiness, direct engine checks, candidate handler/storage checks, deployment and end-user acceptance are distinct states.

## Subsequent shared-release recovery hold

The shared release chat's committed checkpoint `01a80a3fa7b737ffacbd9678278619e194bf512c` updates `docs/handoffs/HANDOFF-2026-10-30-UNIFIED-INTAKE-RAGFLOW.md` and supersedes its earlier Workbench status. Source readback of that checkpoint confirms the following reported state; this chat has not independently re-probed the incident:

- Approved dark nine-card restoration is built and pushed as `b965602957916e2cbd4b4a04481d82e6fa8f8362`. Desired Workbench pin is that commit; deployment `wz30vd18c18vp45nvkowqprp` was queued, with terminal status and served revision still unverified.
- `ovh-app` Docker/HTTPS commands timed out while SSH remained reachable. The browser attempt timed out during OAuth/TLS before Chrome acceptance. No successful restored-card browser proof exists.
- Brain chat owns recovery and attempted a Coolify stop of the new Brain service. No host restart is authorized or needed from this chat. Hold further shared releases until recovery and coordinate with that owner before lifecycle changes.
- After recovery, verify deployment status/served revision, then run the prepared existing-devbox card/browser proof before resuming canonical Intake integration. Do not include the unfinished ProcessingTools patch in a release.
- Preserve source-first B2 unit selection, followed by dataset curation and the selected Dremio collection/navigation composition. Dremio integration and the AI conversation/entity/event workflow remain unimplemented or unverified; neither is completed by the attachment bridge.

This documentation-only checkpoint does not change application pins, trigger deployments or mutate shared services. Earlier independent DuckDB/SBV checks remain their dated results, not evidence of present Workbench availability.

## Nine-card restoration verified - subsequent owner correction

The owner supplied the plain Intake screenshot and explicitly requested the previous workspace. The shared release owner completed the existing `b965602957916e2cbd4b4a04481d82e6fa8f8362` restoration through Coolify deployment `sgfp91kuyczae7kfbazvrxbe`, now FINISHED. This supersedes the pending-restoration status above, not the unfinished ingestion features.

- Independently read back the new container `workbench-xjbuo6drbwjfby75lalk8bk7-20261030T192102` as healthy, image digest `sha256:380f6edf1ebb8d0f3b31dd0bd492e75a9d483e8ad51544847e5e4d66ce0a5b09`. Actual `/workspace` returned HTTP200 and served `/assets/index-DaXBTmFv.js`.
- The release owner's real OAuth-authenticated Chrome run on the existing VPS devbox passed all nine dark cards, Source Package expanding the canonical unit browser inside its card, actual `/api/unit-catalog`200 with no alternate header, RAGFlow within its card, and cold reload restoring all nine cards. Responses were not mocked. An initial startup502 cleared before the successful full rerun.
- This chat independently retrieved the result and screenshot, inspected the rendered cards, and retained them at `.local/workspace-restore-20261030/{result.json,cards.png}`. The original proof remains `/tmp/intake-card-restore-proof/` in the existing devbox. No second deployment or browser run was triggered by this chat.
- Cause: the integration made `UnitIntakeWorkspace` the default page while the nine-card `SelectedUnitWorkspace` was retained but bypassed. The deployed restoration makes the cards the default again and embeds Intake in the selected card. It does not revert parser/storage/index changes or establish complete source processing.

The narrow UI restoration is live and browser-verified at `https://workbench.tilapia-skilift.ts.net/workspace`. No additional feature release was included. Continue the remaining canonical Intake work only under the current owner scope and shared release ownership above.
