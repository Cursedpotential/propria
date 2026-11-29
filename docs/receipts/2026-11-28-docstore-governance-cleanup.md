# Docstore current-guidance cleanup — November 28, 2026 (Eastern)

**Source metadata prepared; five flag updates executed and independently read back.** This receipt covers 39 exact documentation sources: 24 historical compact summaries and fifteen mixed historical authority documents. Thirty-seven currently require a status transition to `superseded`; two compact summaries are already superseded and remain unchanged. The candidate retains runtime source admission, the existing private-source indexing authorization, all source bodies and historical access. It does not publish private summaries to Git.

The source metadata has not been claimed deployed by this receipt. The publishing owner must add the live indexing and retrieval readback after applying the reviewed candidate. The completed flag actions are distinct: four existing architecture flags are now superseded, and one self-identified synthetic test flag is retracted, all through revision-guarded writes. No new flags were created.

The [machine-readable preservation and disposition manifest](2026-11-28-docstore-governance-cleanup.manifest.json) contains exact source keys, document IDs, body and mirror hashes, chunk identity/text digests, archive references, metadata changes, flag revisions, retained clauses and verification conditions. It contains no private source bodies or unrelated conversation text.

## Governing basis and scope

The [current specification entry point](https://github.com/Cursedpotential/propria/blob/40e20801c94c9da9bd98cf291863c97739b91709/docs/specifications/00_START_HERE.md), [PRP-001](https://github.com/Cursedpotential/propria/blob/40e20801c94c9da9bd98cf291863c97739b91709/docs/specifications/PRP-001_Constitution_and_Governance.md) and [engineering standard](https://github.com/Cursedpotential/propria/blob/40e20801c94c9da9bd98cf291863c97739b91709/docs/specifications/standards/engineering.md) direct normal work through scoped current specifications. Historical material remains available for explicit audit and recovery of unresolved requirements. The [November 28 disposition record](https://github.com/Cursedpotential/propria/blob/40e20801c94c9da9bd98cf291863c97739b91709/docs/archive/documentation-reconciliation-20261127/dispositions-20261128.md) records the archive-preserving approach; it is not evidence that every clause in these newly reviewed sources has already been reconciled.

The first six candidates were returned by an explicit active-status Docstore search for `five audit plan families graph intermediate work products conformance November 28`. Three more current-authority sources contained direct conflicts with later owner decisions. The private-source review identified 24 compact summaries, including one of those first nine. That first union is 32 sources, not 33. A bounded follow-up found seven mirror-only sources that still prescribe explicitly replaced provider/system routing or the superseded mandatory hash gate. Their approved addition makes the frozen scope 39 sources. The other ten mirror-only sources and four already-retracted duplicate projections remain unchanged.

**Superseded guidance is still preserved evidence.** Every applicable unresolved requirement remains available for targeted recovery in TASK-11. This cleanup does not convert dated OPEN, OWNER or UNVERIFIED items into completed work; cancel surviving owner requirements; undo applied migrations; or claim current implementation acceptance.

## Exact candidate

| Measure | Verified candidate |
|---|---:|
| Unique source documents | 39 |
| Before statuses | 15 active; 22 unverified; 2 superseded |
| Documents requiring status change | 37 |
| Associated chunks | 3,372 |
| Before chunk statuses | 1,742 active; 1,340 unverified; 290 superseded |
| Existing CSV rows changed | 18, status field only |
| New bounded metadata rows | 19 |
| Existing superseded rows unchanged | 2 |
| CSV row count | 504 → 523 |

The candidate is `modules/Probata/probata/scripts/docstore/mapping/docs-ingest-mapping.csv`, SHA-256 `a645461e027506df7be92089e937593dfaa8eb826900475ff84129b31ac00b37`. Its baseline Git blob is `391249e6b38158c380f39973bbc3aebdedfa84ae`, baseline SHA-256 `705578f8e99ce39968708739e73364e285e58743b4d3a541a25016a58a64069e`.

All existing metadata fields other than the 18 necessary statuses remain byte-for-byte unchanged. The nineteen new rows apply explicit metadata to twelve previously unmapped private compact summaries and seven bounded obsolete-routing sources. They preserve observed document type, domains and generic source titles. Each new `bytes` and `sha256` value describes exact raw existing mirror bytes, not normalized text; normalized indexed hashes are recorded separately. No private content or inferred personal title is added.

### Eight initially identified mixed authority sources

| Canonical source path | Before status | Chunks | Reason to supersede current guidance |
|---|---|---:|---|
| `docs/CHANGE-ORDER.md` | active | 63 | Dated Agno/Weaviate architecture and migration/cutover commands are mixed with historical completion receipts. The current owner-directed specification routing supersedes this change ledger as current instructions. |
| `docs/DEBT.md` | active | 50 | The mixed debt register still describes Agno/Weaviate cutovers, retired component deployment gates and old storage authority as current operational work. |
| `docs/MASTER-TODO-2026-08-18.md` | active | 21 | The dated resume ledger directs active Weaviate, Graphiti and Neo4j work, which later explicit owner decisions retire. Current specifications and Stele own present task routing. |
| `docs/MASTER-TODO-2026-09-09.md` | active | 103 | The dated resume ledger still directs Weaviate/Agno-era work and old authority routing. Current specifications and Stele TASK-11 govern present requirements and acceptance. |
| `docs/PROJECT_CANON.md` | active | 29 | The mixed architecture document still routes all catalogs/search to Unity Catalog and keeps SuperIndex in PostgreSQL while the current owner decision replaces that target. Current PRP-001/002/003 and scoped module contracts supersede its current-authority role. |
| `docs/handoffs/HANDOFF-2026-09-09-current-state.md` | active | 17 | The dated current-state handoff instructs never shutting down Neo4j and keeping documents in an embedded desktop database. Current owner decisions retire Neo4j and define the current remote data/storage roles. |
| `docs/reviews/2026-08-23-cross-repo-evidence-audit/claims-src-edisc-gap-analysis.md` | active | 38 | The static August gap audit is tied to an old repository revision and retired architecture. Its dated implementation claims must not govern current work as active facts. |
| `docs/reviews/2026-09-06-naming-and-rename-session-digest.md` | active | 511 | A long dated conversation digest is a source for audit recovery, not current instructions; current nomenclature, module roles and authority routing are defined by the working specifications and later explicit owner decisions. |

These sources retain original receipts, old task identifiers, source/native-data preservation requirements, candidate-not-fact discipline, grounded citations, context/evidence separation and unresolved workflow/acceptance obligations. The manifest gives each source's current replacement routing and its retained clauses. Original mixed text stays available as history rather than silently governing new work.

### Seven bounded obsolete-routing sources added

All seven were unverified at capture. Their complete indexed bodies and 42 associated chunks were hashed before any source-metadata change. Each normalized mirror hash exactly matched its indexed body. Runtime source admission and private original bytes remain intact; only current-guidance lifecycle metadata changes.

| Exact mirror key | Superseded instruction | Surviving requirements |
|---|---|---|
| `probata/decisions/2026-09-12-authentik-owner-correction.md` | Directly assigns public login/policy/session to Authentik. The current Intake contract identifies Logto as the authentication lane; this old provider routing is superseded. | Distinct trusted-owner/public-browser lanes and server-side authorization requirements survive. |
| `probata/decisions/2026-09-12-intake-workflow-visibility-and-repair-gate.md` | Directly assigns an operational/dependency projection to Neo4j. PRP-001 explicitly retires Neo4j. The package-integrity clauses are not misclassified as an obsolete custody gate. | Durable visible operation state, source preservation, truthful waits, explicit partial results and safe next actions remain requirements. |
| `probata/decisions/2026-09-14-intake-native-panels-no-iframes.md` | Directly requires every Intake surface to run inside native Xplorer panels. PRP-001 explicitly retires Xplorer; current retained Intake interfaces govern routing. | Shared selection/state, real data, clear unavailable states and case-specific integration judgment remain useful requirements. |
| `probata/decisions/2026-09-22-the-six-steps.md` | Requires the superseded step-3 hash before the user workflow proceeds. Current context-first rules remove mandatory custody/hash gates; retain source discovery, processing, reading and context-completion goals. | Source discovery, readable originals/results, suitable processing and context completion remain product requirements. |
| `propria/decisions/2026-10-05-single-case-operating-flags.md` | Directly requires preserving the old Authentik public boundary. Current Logto routing supersedes that provider instruction. Single-case and source identity remain applicable. | Single case/source identity and independent scoped controls remain substantive requirements. |
| `propria/decisions/2026-10-30-adr-0101-containers-packages-conversations.md` | Directly assigns the source catalog search/tree to SuperIndex. PRP-001 explicitly retires SuperIndex; preserve the container/package/native-source requirements. | Container/package preservation, native attributes, party/device perspective and source-specific processing obligations remain original owner requirements. |
| `propria/planning/custody-analysis-20261007/CURRENT-OWNER-STEERING.md` | Directly sends AI conversation bodies to Weaviate. PRP-001 explicitly retires Weaviate; PRP-003 defines current context/storage roles. Private original design obligations remain preserved for targeted recovery. | Private original design-source continuity, complete native/source versions, truthful unknowns and distinct context/analysis/evidence phases remain requirements. |

These are direct routing conflicts, not retirement by keyword or age. The workflow-visibility document is included because it explicitly assigns a projection to Neo4j; its file-integrity/package-preservation clauses are not labelled an obsolete custody gate. The Metabase receipt's dated, unapproved ingress proposal is left unchanged, as are generic catalog principles, explicit recovery exceptions and historical quotations. No additional semantic expansion is included in this release.

### Twenty-four compact summaries

The exact inventory is in the manifest. Twelve are existing nested Probata summaries; twelve are private mirror-only summaries across Probata, Consignatio, Intake and Advocatio. Every private mirror file exists, and every normalized mirror hash matches its complete indexed body hash. This verifies present source/index identity without copying any body into the report or Git.

The owner's specific private-indexing authorization remains effective. Runtime admission and the source mirrors are retained. `blocked_patterns` prevents private compact bodies from entering Git-derived publication; it must not be interpreted as authority to delete the authorized private mirror or its historical index. The publisher retains existing mirror-only files and the persistent mapping classifies the exact 24 as superseded. Current approved decisions are found through current scoped specifications; the full recaps remain accessible for requirement recovery.

## Body, source and archive identities

Full indexed bodies were read inside the existing VPS Docstore process and reduced to hashes and byte counts; large connector previews were not used as completeness evidence. All 39 document `content_hash` values matched their full indexed body SHA-256. For each source the manifest records the exact ID, old status, full body hash/size, chunk count, status distribution and a digest of sorted `(chunk ID, text SHA-256)` pairs.

For the original nine mixed-source candidates, Git source and November 27 archive copies were checked as exact pairs. The archive rows remain `snapshot-preserved; audit pending`; lifecycle cleanup does not rewrite that semantic-audit status. Three of those sources—`DEBT.md`, `PROJECT_CANON.md` and the August 18 master TODO—have distinct Git/archive versus existing mirror/index versions. All identities are recorded separately. A status-only operation must preserve the old indexed body; subsequent Git source publication is a separate content-change boundary that requires its own retained-source receipt.

The naming-session digest has no source-version discrepancy: its 421,816-byte Git/mirror source at `0e03e9c1878c1bb7b7032c19b6e812046737dd2be874fa18a060f03972597d37` becomes exactly the 422,132-byte indexed body at `cd320caa42f49a56c51d2322525224121cbdd2ad7458a86c1fd9fb6a99a4cfc1` through the existing non-BMP normalization. That transformation was reproduced from the complete Git source.

## Five flag changes completed

The publishing owner applied and independently read back all five revision-guarded requests on 2026-11-29 UTC (November 28 Eastern). Each response reported `source_document_modified=false` and `indexing_triggered=false`. Titles, summaries, priority, authority and domains were preserved exactly; the receipt retains the original and resulting summary hashes without publishing the full text.

| Exact flag subject | Revision | Read-back status |
|---|---:|---|
| `note:ai_chat_content_extraction_20261006` | 9 → 10 | superseded |
| `note:workbench_rebuild_current_20261018` | 1 → 2 | superseded |
| `note:ccc_intake_docstore_boundaries` | 1 → 2 | superseded |
| `note:intake_original_surface_contract_recovered_20260912` | 1 → 2 | superseded |
| `note:synthetic_race_fba8f9905a524e7cb6d5e41a7a10d8c9` | 1 → 2 | retracted |

The four mixed architecture flags routed work through retired Weaviate, Neo4j, SuperIndex or Xplorer components. Their current replacement basis is [PRP-001 §5](https://github.com/Cursedpotential/propria/blob/40e20801c94c9da9bd98cf291863c97739b91709/docs/specifications/PRP-001_Constitution_and_Governance.md), [PRP-002](https://github.com/Cursedpotential/propria/blob/40e20801c94c9da9bd98cf291863c97739b91709/docs/specifications/PRP-002_System_Architecture.md), [PRP-003](https://github.com/Cursedpotential/propria/blob/40e20801c94c9da9bd98cf291863c97739b91709/docs/specifications/PRP-003_Data_Knowledge_and_Storage.md) and the [retained Intake contract](https://github.com/Cursedpotential/propria/blob/40e20801c94c9da9bd98cf291863c97739b91709/modules/Consignatio/Intake/docs/contracts/platform-interfaces.md).

Surviving clauses remain explicit: context-first processing without evidence/custody gates; AI as context; complete originals and native timestamps; source/version continuity; source-grounded typed knowledge; downstream reviewed Analysis publication; distinct code/document corpora and scoped credentials/locks; useful source reading, previews and exact selection. The old Workbench flag's Timesketch, relative-time, conflict-review and four-mark clauses remain historical obligations requiring explicit current disposition and acceptance. The synthetic note is retained as test evidence, without an active governance flag.

## Exact duplicate handoff

Two Git paths contain the same October 14 read-only UI audit: `modules/Probata/probata/docs/reviews/10-23/outputs/handoff.md` and `docs/planning/workbench-rebuild-20261018/evidence/handoff.md`. Both have Git blob `38fef1ed23f3530d72b2f63f66a38a3178d5f152` and SHA-256 `4d2f23e2b77e0b328f4933e8efa2b7424a5a27e5a404de51de6c7a77fb78a25e`.

Preserve both originals. Keep the existing indexed `propria/planning/workbench-rebuild-20261018/evidence/handoff.md` route and explicitly exclude only the newly admitted duplicate `probata/reviews/10-23/outputs/handoff.md` from a second projection, with the canonical alias recorded. No global unique-hash schema change is necessary. The handoff's unresolved UI findings remain preserved; a duplicate copy is not a completed audit obligation.

## Durable ingestion and retention checks

The flow assigns mapped status to document and chunk rows. A database-only edit could be overwritten by a later run if the persistent mapping stayed active or unverified. The source metadata candidate must ship with the metadata-fingerprint/skip-gate correction, so an unchanged Markdown body does not suppress changed governance metadata.

This candidate retains compact source admission and does not request source retraction. That distinction matters because the current retention wrapper preserves document bodies but a fresh named source retirement can still delete chunks/edges unless they were already marked retracted. The safe historical-retention sequence used for the prior 180-document cleanup remains separate from this metadata-only classification. No broad source exclusion or whole-store retirement is authorized by this receipt.

The publishing owner should verify:

1. Exact source IDs and old hashes still match before the metadata transition; concurrent changes are reconciled explicitly.
2. For a status-only step, all 39 full body hashes, 3,372 chunk identities/text digests and all 24 private mirror raw hashes remain unchanged. Later intentional Git-content updates receive a separate source-change receipt.
3. The official indexing path reads the persistent metadata, and a second run with unchanged source bytes does not reactivate old guidance.
4. Default current retrieval excludes superseded/retracted items; explicit all-history and exact source/ID reads retain access.
5. The prior 180 retracted documents and 1,645 chunks remain retired and preserved. Their [index reconciliation](https://github.com/Cursedpotential/propria/blob/40e20801c94c9da9bd98cf291863c97739b91709/docs/handoffs/HANDOFF-2026-11-28-docstore-index-reconciliation.md) and [full-sync receipt](https://github.com/Cursedpotential/propria/blob/40e20801c94c9da9bd98cf291863c97739b91709/docs/handoffs/HANDOFF-2026-11-28-docstore-full-sync.md) are bounded prior evidence, not proof that this new metadata candidate has run.

## Remaining limits

All seventeen mirror-only decision/receipt sources remain preserved. Seven receive only the bounded obsolete-routing metadata classification described above. The other ten stay unchanged: nine canonical projections remain unverified and the infrastructure snapshot stays superseded. Four older duplicate projection rows stay retracted. Exact IDs, hashes, per-source observations and surviving requirements are in the manifest. Generic catalog principles, explicit recovery exceptions, dated observations, current bulk/package requirements and sources with unresolved authority are not retired merely because no current Git copy exists. Requirement-level recovery remains TASK-11 work.

The 70 other previously observed active docs-domain flags were not semantically retired. This is a precise cleanup candidate plus five completed flag actions, not a claim that every historical instruction is reconciled, all plans are implemented, owner review is complete, or the entire Docstore is already clean.
