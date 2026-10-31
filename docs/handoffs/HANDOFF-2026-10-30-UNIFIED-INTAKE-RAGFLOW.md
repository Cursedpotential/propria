# Unified Intake / RAGFlow checkpoint — 2026-10-30

Byline: Codex, GPT-6. Owner requested a committed checkpoint because usage is nearly exhausted. Stop new implementation; resume from these commits, not from the shared dirty checkout.

## Owner contract — newest corrections govern

- ONE Intake workflow covers discovery, complete-unit membership, dataset curation, Case Vault placement, processing and review. RAGFlow is its dataset/chunk interface, not a second source/unit authority.
- Existing originals mostly already reside in B2 under scattered prefixes. Select those existing objects; no re-upload prerequisite.
- Placement into the proper Case Vault home STILL belongs in the workflow. The selected unit is the copy root; preserve internal paths/companions. Ancestor paths remain provenance, not extra destination folders. Copy and verify; preserve originals and use quarantine policy for old copies. No permanent file deletion.
- Go orchestrates ALL operations through Temporal. Each operation is a separate server Activity. SBV streaming parsing remains the multi-GB SMS exception; the shared SBV-style viewer serves all message platforms. Dedicated DuckDB transforms appropriate bounded parsed records.
- Actual/normalized/derived data belongs in existing hosted SurrealDB/SurrealFS; originals in B2. PostgreSQL journaling only; Weaviate retiring; Neo4j sidelined. No new infrastructure.
- Same declared case identity; LIVE is normal. DEV mutations fail until real isolation exists. Fresh scope: `intake-probata-rebuild-20261029`. No historical bulk enrollment, hash/admission/promotion/approval gate for context.

## Coordination and ownership

Owner explicitly authorized direct messages among active chats. Correction and exact release/cleanup details were delivered to both peers.

| Chat | Responsibility |
|---|---|
| `01a18cbe-ee89-7d10-a0ce-8c3103b7c6c4` | Whole-unit canonical registration, complete membership/placement, Go workflow, SBV streaming parser and Surreal attachment publication, dedicated DuckDB callers. Prepares focused increments; does not race shared releases. |
| `01a18cbf-0c73-7ad3-846f-5dcb4344ea1d` — this chat | Shared-app release integration, RAGFlow UI/curation adapters, canonical context reader. Stop extending standalone dataset processing/source identity. |
| `01a188eb-a760-77c1-bb55-f4e76e2994a4` — Resume Propria Intake rebuild | Brain + official agent memory, tool-runtime release, coordinated SurrealKV migration. Notify both peers and obtain explicit writer-pause acknowledgements before DB cutover. No pause/cutover acknowledged by this lane. |

The Intake peer was last observed waiting on approval while preparing registration/processing contracts. Do not bypass another chat's approval. Recheck its current status before resuming; historical status is not current authority.

## Committed, pushed and deployed

All changes below were committed with private Git indexes/commit-tree on the actual deployed parent; the shared checkout/index was not broadly staged, reset, cleaned or stashed. Release branches are NOT claimed merged into main. Reuse these branches and preserve concurrent work.

| Existing Coolify app | Current source SHA / branch | Terminal deployment |
|---|---|---|
| Workbench `xjbuo6drbwjfby75lalk8bk7` | `872ed1a0a6202ceca10d5d370ecc057205e456be`, `codex/unified-intake-workbench-20261030` | `v1v4l10vpkmyonv4tppey7aw` finished |
| SuperIndex API + Python worker `f12skzwshwp85b1k4lbgm0pp` | `44dd507b2f3c2e6407e9af183a6e9226059f6355`, `codex/unified-intake-backend-20261030` | `ga2fa4vc302vdojyotbf6srt` finished |
| Go worker `d24bb9eoo47qtw9eq1xc6u64` | `046f51a4118f9cd13fd70228317ffc9f9ccdeedc`, `codex/datasets-worker-r4-20261030` | `obfsxfo7dfcapvsgbpdlmu6d` finished |
| Starter `r1084s1lsm80fsv4ol9ocij0` | `c46986dedd01adef582a3d13364054dc67051de2`, `codex/datasets-starter-20261030` | `s0mapnuoc6rwks6oiet4ihij` finished |

Latest observed containers: SuperIndex `superindex-f12skzwshwp85b1k4lbgm0pp-20261030T181355` healthy; Python worker same suffix running; Workbench `workbench-xjbuo6drbwjfby75lalk8bk7-20261030T181417` healthy. Names are dated observations; rediscover before commands.

Actual user URL: https://workbench.tilapia-skilift.ts.net/workspace . `/datasets` is a compatibility entry to the SAME Intake workspace. Separate primary Datasets navigation was removed. `/read?context_unit=...&occurrence=...&version=...&generation=...` mounts the canonical reader and never falls through to legacy readers on an incomplete canonical selection.

## Implemented source

- Workbench `web/src/app/datasets/*`: retained RAGFlow-inspired collection/configuration/documents/chunks/metadata/retrieval/artifact/log panels, donor pin/license provenance. `dataset-panels.tsx` is a reusable view; `page.tsx` mounts shared Intake.
- `web/src/components/units/unit-intake-workspace.tsx`: shared canonical unit browser, source reader and RAGFlow curation. Preserves `context_unit/occurrence/version/generation` URL coordinates. Derivative chunk identity uses `chunk_generation`, not the canonical generation parameter.
- Peer unit browser/client imported from `e204f63ec84db0f545638e250194d237a238a34e`. Its `context_unit_catalog` was initially a READ PROJECTION, NOT complete membership authority. Missing membership remains explicit. Do not infer completeness from its presence.
- `web/src/components/context/context-message-reader.tsx` and `web/src/lib/context-reader-client.ts`: actual SBV CollapsibleText/bubble presentation over canonical ContextRecord pages, branches/parents/tools/created works/native inspector, exact original links. Only explicitly authorized same-origin media references render; unresolved attachment pointers remain visible.
- BFF `api/app/runtime/context_reader.py`: `/api/context-reader/{source,generation,records,original}`. Server-owned actor/matter, exact pins, original ranges, no parsing or old-PG fallback.
- Intake `investigation/context_reader.py`: `/context/reader/*`; reusable `canonical_selection(...)` first checks fresh actor/matter/unit projection, then exact canonical SourceVersion and generation. ContextStore itself is matter-scoped, so do NOT bypass the actor visibility check. Catalog membership remains `unknown|declared_unverified`, `membership_complete:null`.
- BFF `datasets.py.connection` now propagates trusted `X-Propria-Subject` from authenticated uid; client-supplied identity is not forwarded. Native POST dataset documents verifies exact canonical source through `canonical_selection` before adding curation membership.
- Removed dataset-based unit IDs and invented attachment occurrences from BFF linking/upload attachment. Existing SourceVersion must survive unchanged. B2 URI comparison preserves object/version identity when one reference includes versionId and the listing does not.
- Earlier standalone `datasets/*` backend/store/Activities and Go `engine/datasets/*` remain preserved and registered. They are NOT the approved authoritative Intake processing path. Shared UI withholds standalone upload/link/parse; do not extend or advertise the old pipeline as the unified workflow.
- Update 2026-10-30 (ADR-0101): the standalone `datasets/*` backend, store and Activities, Go `engine/datasets/*` (workflow, runtimeapi routes, starter composition) and the Workbench BFF `/api/datasets` routes were removed on branch `retire/standalone-datasets`, as was the separate Datasets navigation. The `web/src/app/datasets/*` curation panels are retained and show a not-connected state until rewired to the canonical unit path; `/datasets` stays as a redirect into the unit workspace. The BFF `connection()` helper moved to `api/app/runtime/intake_connection.py`.

## Verified — distinguish from incomplete acceptance

- Production TypeScript/Vite build of shared workspace/reader candidate passed on existing VPS devbox. Frozen reader/panel source matched candidate blobs. Targeted frontend ESLint had zero errors, six Fast Refresh warnings.
- Native reader Ruff and Python compilation passed. No new mocked tests were added under the current live-testing rule.
- Real hosted preflight read 11 canonical records across six pages; exact source/generation, native fields and six isolation negatives passed. No schema/fixture writes for this test.
- AFTER deployment, `backend/tests/live_context_reader.py` PASSED against SERVED HTTP routes: canonical source/generation; 11 records over six pages; other actor/matter/unit/occurrence/version/generation rejection; matter/provider override rejection; page/cursor bounds; exact B2 original range and security headers.
- HTTP original test independently compared the returned range with `PinnedSourceReader` reading the actual pinned provider object. `original_range_sha256=b9528a60c014dccaea2031943e11f6f937934aef8e133b521b97f36ef95ac9e8`. Record digest `af492ec5de2783984e2a8043d8e6ced331a13a6f62edcdab034676999dc36469`.
- Initial invocation incorrectly assumed the retained fixture original was unavailable and therefore failed its expectation; rerunning the FULL normal verification without that flag passed, including real provider bytes. Do not treat the first failure as a successful missing-source test.
- Retained validation actor: `duckdb-validation-20261030`, matter `01a0f751-e07b-75cc-9ad5-63ad9449a8ba`, unit `duckdb2-validation-chatgpt_json_array`, occurrence `duckdb2-validation-20261030-chatgpt_json_array`, version `duckdb2-original-v1-chatgpt_json_array`, generation `dedicated-duckdb2-retained-v1`. This is an existing labeled validation scope, not owner-case enrollment.
- Earlier standalone browser test verified real new-file B2 upload and cleanup, then caught missing process idempotency key. Fixed in WB ancestor `8f6c0a163ec62ed78d894ccc3db9d94d0e1e75eb`. That test is NOT existing-B2 unit discovery/placement/processing acceptance. Its synthetic original remains retained; test dataset tombstoned and active list empty.
- Unified workspace browser journey, whole-unit placement, canonical processing, actual canonical chunks, and full RAGFlow parity remain UNVERIFIED/INCOMPLETE. No owner acceptance claimed.

## Historical cleanup completed and limits

Owner explicitly ordered historical processing records/derivatives cleared while preserving originals/catalog.

- PostgreSQL explicit locked 123-table dependency closure, RESTRICT (no CASCADE), guarded empty external dependents: committed. Latest readback source_versions=0, normalized_records=0, raw_record_identities=0, content_chunks=0; retained original refs=2224 and source refs=742 preserved.
- 21 precisely scoped old Intake/Proffer/CaseBible/AI/Doc/Msg/WbU09 Weaviate classes independently read back with total remaining=0. Schemas restored. Other platform/legal/memory domains untouched.
- Temporal batch `822d9b01-72ce-4853-8151-a6a74b5d2e13` completed 907/907 historical processing execution deletions. New concurrent Synapse/DuckDB validation runs were excluded. Existing inventory/index schedules were already paused and stayed paused.
- 16 old local derivative targets moved to `/data/probata/volumes/proffer/to_be_deleted/historical-processing-20261030`; receipt there. 17 original/created-work files hash-verified unchanged. Source-object storage preserved. Only owner deletes quarantine.
- Do NOT claim every B2 derivative byte was removed: mixed retained AI packages and `.derived/` SMS prefixes require exact member-level provenance before cleanup. Originals, attachments and created works must not be swept away with stage outputs. Old APIs no longer independently discover orphaned scratch artifacts after PG/Temporal authority removal.

## Prioritized TODO — resume here

1. Receive/review Intake peer's FINAL canonical registration/process/resolver commit and schemas; preserve live parent pins above. Its latest resolver proposal is `/context/unit-catalog/resolve-source`, returning `status:resolved|unresolved|ambiguous` and `matches`. CURRENT BFF link still awaits adaptation from its earlier `/resolve` single-source proposal. Canonical UI withholds that incomplete action. Do not claim existing-source attach works yet.
2. Integrate ONE Go-owned whole-unit registration/discovery/placement/process workflow. Peer is preparing `IntakeUnitWorkflow` and `/context/unit-catalog/commands/register`, canonical declaration/members/CAS before extraction; missing companions remain visible, context is not held behind evidence/hash/admission gates. Do not ship preliminary typed shapes without peer review.
3. Wire Sources selected existing B2 object/unit directly into this workflow; resolve existing unit/member/source IDs, handle ambiguity explicitly, register a genuinely new unit only through the canonical command. Preserve selected-root boundary and full original provenance. Proper Case Vault placement remains required; verify destination and retain/quarantine old copies under owner rules.
4. Replace/retire the standalone dataset process dispatch with canonical unit process commands. Dataset curation references canonical sources/generations, not duplicate parsed bodies or dataset-derived unit IDs. Preserve useful retained code; no fresh replacement system.
5. Canonical Chonkie generation Activity is PROPOSED ONLY, NOT IMPLEMENTED. Proposed names `context_chunk_generation_activity` and `context_verify_chunk_generation_activity`, canonical ContextStore Generation + semantic_chunk ContextRecords, normalized-parent/native/span locators, no dataset payload. Agree with Intake peer before writing; Go owns ordering. AI requires actual scan/tag → split → chunk, not per-message search chunks or pretend tagging.
6. Complete peer's SBV streaming SMS + SurrealFS attachment sink and independent readback. Shared viewer is for ALL message platforms; do not route multi-GB SMS XML through bounded generic parser/DuckDB whole-file XML. Preserve all native fields, dates, branches, companions and unresolved refs.
7. Wire actual canonical chunk records, edits/enabled state, selected-source highlights, metadata/retrieval and artifacts into RAGFlow views. Donor OCR/vision, title/table chunking, extractors, rerank and pipeline adapters were NOT implemented; visibly unavailable controls are not full-module completion.
8. Existing VPS browser acceptance: real existing-B2 selection → full unit → proper home copy/verify → Go/Temporal processing → canonical Surreal generation → same-workspace SBV and RAGFlow chunks/source → recovery/reopen. Verify fresh owner baseline; remove only scoped test derivatives via approved lifecycle, preserve originals. No mocked responses/new infrastructure/desktop browser.
9. Coordinate shared SurrealKV cutover before any active-writer pause. Brain peer owns migration/tool-runtime; preserve every namespace, credentials, source data and memory. Do not treat this handoff as migration approval.
10. Reconcile release branches into the integration branch/main with explicit reviewed paths; do not wholesale-copy the shared dirty tree or overwrite peer revisions. Update verification receipts after actual live journey.

## Pickup artifacts and commands

Ignored scratch: `.local/datasets-20261030/` contains release JSONs/private indexes, `prepare-unified.py`, `patch-release.py`, browser harness `browser.mjs`, prior release receipts. `unified-1/*.json` are preparation receipts and originally say deployed:false; terminal deployment evidence in this handoff supersedes that field. Do not rerun scripts against an existing private index or blindly redeploy their old pins.

Existing devbox: `devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, ovh-files. Candidate build under `/tmp/intake-unified-build`; log `/tmp/intake-unified-build.log`. Prior browser reports under `/tmp/datasets-proof/`; standalone script must be rewritten for canonical workflow before reuse. Auth uses existing mounted devbox OAuth file; never print credentials.

Read-only served reader check, inside the current SuperIndex API container after copying `backend/tests/live_context_reader.py` to `/tmp/live-context-reader.py`:

```sh
python /tmp/live-context-reader.py --url http://127.0.0.1:8765/context/reader --subject duckdb-validation-20261030 --matter 01a0f751-e07b-75cc-9ad5-63ad9449a8ba --unit duckdb2-validation-chatgpt_json_array --occurrence duckdb2-validation-20261030-chatgpt_json_array --version duckdb2-original-v1-chatgpt_json_array --generation dedicated-duckdb2-retained-v1
```

Service token is read from existing `PROFFER_PLACEMENT_SERVICE_TOKEN_FILE`, not supplied on the command line. Rediscover container names. Verify current Coolify branch AND pinned SHA before deploying; a branch push alone does not change a pinned release. Use existing Coolify deployment skill, existing services, exact receipts and actual workflow readback.


## Final low-usage UI correction and server incident — supersedes earlier UI status

Owner explicitly requires the approved dark nine-card workspace. The plain default Intake workspace introduced by this lane was a UI regression. Built restoration is COMMITTED/PUSHED as `b965602957916e2cbd4b4a04481d82e6fa8f8362` on `codex/unified-intake-workbench-20261030` (parent `872ed1a0a6202ceca10d5d370ecc057205e456be`). It restores the nine-card default; Source Package, conversation reader and RAGFlow expand inside those cards with the nested alternate workspace header hidden. `/datasets` uses the same card entry. Source coordinates are preserved. Production TypeScript/Vite build passed on the existing VPS devbox.

Coolify Workbench pin was set to b965602 and restoration deployment `wz30vd18c18vp45nvkowqprp` was queued. DO NOT CLAIM IT LIVE-VERIFIED: deployment-status GET stalled, ovh-app Docker commands timed out, and the Workbench URL returned HTTP000/timeouts from both desktop and host probes. SSH itself remained reachable. The Brain chat confirmed native Brain requests/pollers stalled and attempted a Coolify STOP of the new Brain service to recover app-host availability. No host power/restart action or direct managed-container stop was taken by this lane. Coordinate with that chat before further lifecycle changes; it owns the Brain pause/recovery.

Actual authenticated Chrome proof is prepared at `.local/datasets-20261030/verify-card-restore.mjs` and copied to `/tmp/verify-card-restore.mjs` in existing devbox. Expected checks: nine visible dark cards, Source Package expands canonical browser with actual catalog API200 and no second workspace header, Back returns nine, RAGFlow opens inside its card, cold reload shows nine. Outputs target `/tmp/intake-card-restore-proof/`. The first invocation stalled before useful output while authentication/app host was unavailable. A local subsequent script revision adds a 15-second OAuth fetch timeout; recopy that revision before rerun. NO successful browser proof exists at this checkpoint. Finish this check first when service availability returns.

Unfinished native Processing integration is preserved ONLY as `.local/datasets-20261030/post-card-native-processing.patch` and current uncommitted owned edits. It references a pending `ProcessingTools` component and MUST NOT be included in a release until that component and native BFF exist and build. b965602 is self-contained and excludes those imports. The Brain chat owns the new component/BFF files. Root owns `app/tools/page.tsx` and card mounts. Newest owner instruction STOPS old Atomic Tools/catalog/runner focus: use native Brain/current Intake in the main cards, no old runner iframe, replacement dashboard, hash/approval context form or tool-catalog workaround. The Brain chat is retiring `/runner` separately. Do not let this work block restoring the cards.

Latest AI MVP scope is conversation plus entities and events from an existing AI export; work products/PDFs/documents can wait. Dedicated DuckDB handles conversation ELT; Python handles model extraction; Go/Temporal orchestrates. Existing Synapse projection is NOT model entity/event extraction. Brain deployment/actual readiness remains the Brain chat's responsibility. Canonical AI processing, scan/tag/split/chunk and end-to-end entity/event acceptance remain unwired; no competing extractor was implemented. The canonical unit registration core is now pushed at `32ed699db9c215d269ad5e3ed39924857a58f755` on `codex/logical-units-20261030`, atop b6bef74d/e204f63. Peer-provided focused registration/attachment handoff is `203f81d5c890ac6187232e848eedbd24c1ee7dfe`, `docs/handoffs/HANDOFF-2026-10-30-INTAKE-DUCKDB-SBV.md`; consult it after renewal, not a stale branch baseline.

AFTER USAGE RENEWAL ONLY: owner rejected name-first dataset creation. Browse existing B2 bucket/directory/catalog, select files/complete unit, THEN create/curate a dataset. Brain peer reports owner-selected Dremio Spaces/folders/virtual-dataset donor composition for navigable atomic-unit collections/classification (attributed reference Engram conv_1NThjqJ8u8oYTRn1Dok2F seq27-28; not independently revalidated here). Do not replace that composition with a blank RAGFlow create form; do not claim Dremio integrated. Latest Surreal authority supersedes older PG canonical-data wording. Save this requirement; do not expand implementation during the final 4% UI repair checkpoint.


## Restoration completed and browser verified — 2026-10-30

THIS SECTION SUPERSEDES THE EARLIER PENDING/UNREACHABLE UI STATUS. Workbench is restored to the approved dark nine-card UI at https://workbench.tilapia-skilift.ts.net/workspace . Exact source `b965602957916e2cbd4b4a04481d82e6fa8f8362`, branch `codex/unified-intake-workbench-20261030`, existing app `xjbuo6drbwjfby75lalk8bk7`.

First deployment wz30 failed during SSH/retried repository clone, leaving the old white workspace running. Clean retry `sgfp91kuyczae7kfbazvrxbe` FINISHED. Replacement container `workbench-xjbuo6drbwjfby75lalk8bk7-20261030T192102` is HEALTHY on existing host port9071/container8020. The brief502 during replacement startup cleared; unauthenticated endpoint403 is the expected auth boundary, not the authenticated product result.

Actual authenticated Chrome verification on existing VPS devbox PASSED after health readiness:
- Nine visible approved cards and actual dark shell computed background rgb(12,15,18).
- Source Package expands the canonical unit browser inside the card; real `/api/unit-catalog` returns200; no alternate workspace header.
- Back returns nine cards; RAGFlow curation expands inside its existing card; real `/api/datasets` returns200.
- Cold navigation to exact `/workspace` retains all nine cards.
- No substituted/mocked responses, no data ingestion or case mutations.

Proof in existing devbox `/tmp/intake-card-restore-proof/`: `cards.png`, `source-package.png`, `ragflow.png`, `result.json`. Local copied proof `.local/datasets-20261030/cards-restored.png` and `cards-restored-result.json`; screenshots are deliberately NOT committed/published. First browser attempt hit the transient startup502; the subsequent full run passed. Both other active chats received terminal revision, healthy container and actual browser proof.

Stop here per owner request. No new feature, redesign, native Processing/Brain component, standalone pipeline, entity/event extraction or Dremio work was deployed in this restoration. Preserve the deferred items and unfinished native-processing patch for after usage renewal. Earlier full AI MVP acceptance remains incomplete. The restored UI must not be swapped back to the plain alternate workspace when those features resume; put functionality inside the approved cards.
