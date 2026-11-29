
### docs/planning/vip-exposure-proposal-20261021.json (2026-10-21)

Machine-readable twin of VIP-EXPOSURE-PROPOSAL (status "proposal_only"): lists the 13 direct Docstore tools, six dispatcher groups (sources 9, index 6, runs 8, graph-advanced 7, reconcile 4, admin 9 native names), discovery tools (`docstore-capabilities`, `docstore-query`, `resource`), search alias `coco-docstore-search`, `all_59_native_names_accounted_for: true`; Search direct 11 + docs_dispatcher 8 + helpers discover/inspect/resource. Same content as the .md rows 3-5 above; no further requirements. (Artifact-like, contract-bearing: names enumerated at lines 7-117.)

### docs/ARCHITECTURE-REFERENCE-RECONCILIATION-2026-10-17.md (2026-10-17)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7-8 | 2026-10-17 | owner (per doc "The owner requested") | "The owner requested removal of stale architecture and infrastructure references, then explicitly included memsearch, claude-never-forgets and Propria Docstore." | reconciliation | n |
| 2 | 13-14 | 2026-10-17 | agent (ChatGPT) | "It reconciles existing decisions; it is not a new architecture selection. Source/configuration evidence, accepted requirements and live verification remain distinct." | principle | n |
| 3 | 25 | 2026-10-17 | agent (per canon) | "One Git root at E:/AI_Workspace/Projects/Propria; application source under modules/; old product remotes are archives." | repo-layout | n |
| 4 | 26 | 2026-10-17 | agent citing DECISION_LOG D-070/D-095 | "Graphiti retired; it is not a baseline, dependency or bake-off gate. Neo4j has separate surviving roles." | stack | y (Graphiti, Neo4j partial) |
| 5 | 27 | 2026-10-17 | agent citing D-073/D-080/D-107/D-151 | "SurrealDB is the accepted governed temporal/analytical engine. Only the legacy Agno operational adapter was retired." | stack, surrealdb | y (Agno) |
| 6 | 28 | 2026-10-17 | agent citing D-107/D-130 | "AgentOS retired; Temporal, n8n, the existing Go engine, ContextForge and Portkey have distinct responsibilities. Agno is a bounded disabled library adapter." | stack | y (AgentOS, Agno, Portkey) |
| 7 | 29 | 2026-10-17 | agent citing D-143/D-144 | "LlamaIndex and LangGraph are included for their defined retrieval, indexing, stitching, extraction and bounded assembly roles." | stack | n |
| 8 | 30 | 2026-10-17 | agent citing D-080/D-158 | "PostgreSQL 18 plus configured pg_duckdb/PostGIS/pgvector; Weaviate search and governed graph projections have distinct roles. Source configuration does not prove current extension installation." | stack | y (Weaviate) |
| 9 | 31 | 2026-10-05 | agent citing owner decision | "Dev and Live retain one approved case identity. Prior identity-switching/reset instructions do not authorize a current rebuild or data rollback." | modes | n |
| 10 | 32 | 2026-10-17 | agent | "CCC, Intake, documentation retrieval, agent memory and case/corpus search retain separate ownership and indexing boundaries." (SYSTEM-BOUNDARIES.md) | boundaries | n |
| 11 | 34-37 | 2026-10-17 | owner (per doc "The owner's direct correction in this cleanup") | "Supabase, Qdrant and Chroma are not the current Propria stack. SQLite is provisional/local to particular apps. Generic third-party adapter support and dated historical research do not establish deployment of any of those products." | stack | n |
| 12 | 47 | 2026-10-08 | owner flag (note:ai_chat_content_extraction_20261006, rev 9) | "October 8: every source enters context without hashing, custody or pre-storage/search approval gates. AI conversations always remain context; bodies/messages stay outside PG and human-SMS normalization. Preserve complete exports and native turn/source locators." | context-ingest, ai-chats | y (hash-first/custody-first gates) |
| 13 | 48 | 2026-10-08 | owner flag (note:context_tool_selection_20261008, rev 1) | "Existing Go engine invokes tools one at a time as tracked Temporal Activities; DuckDB first where capable, Chonkie chunking, bounded Python gaps/hybrid work." | engine, tools | n |
| 14 | 49 | 2026-10-08 | owner flag (note:coolify_validation_route_20261008, rev 2) | "Existing Coolify delivery and Go/Temporal execution; local/static checks are not production acceptance." | acceptance, coolify | n |
| 15 | 50 | 2026-10-05 | owner flag (note:single_case_operating_flags_20261005) | "One case identity and independent operating/feature controls; no shared-Live rollback." | modes | n |
| 16 | 51 | 2026-10-04 | owner flag (note:family_court_convergence_20261004) | "Shared Surreal legal library and platform-wide source traceability; current convergence is distinct from a read-only adapter stage." | family-court, surreal | n |
| 17 | 52 | 2026-10-11 | owner flag (note:case_corpus_search_isolation_20261011) | "Case/corpus search excludes Docstore and development results. Context_Files remains stopped." | search-isolation | n |
| 18 | 57-60 | 2026-10-11 | agent | PROJECT_CANON October 11 amendments "establish newer-owner-decision precedence and correct the whole-product Surreal retirement misreading." | precedence | n |
| 19 | 72-74 | 2026-10-08 | owner (per doc "explicit October 8 scope amendment") | "The September 22 purpose statement remains a dated owner record, with an explicit October 8 scope amendment so its hash/custody wording does not gate current context ingestion." | context-ingest | y (custody-first gate) |
| 20 | 76-77 | 2026-10-04 | agent | "the legal-library description follows the October 4 convergence decision." | legal-library | n |
| 21 | 83-91 | 2026-10-17 | agent | "Each retrieval store must be updated through its own source and write lifecycle. A corrected GitHub document or a new memory note is not proof that old embeddings have been replaced." Docstore source application is separate from indexing; "A full-source reconciliation must preserve all seven registered roots. Selected paths are verification targets, not permission to retire omitted roots." | docstore, verification | n |
| 22 | 93-97 | 2026-10-17 | agent | Memsearch status: server 1.0.2, memsearch 0.4.19+propria8, collection `agent_session_memory_nemotron3`, 80,865 rows, NVIDIA `nemotron-3-embed-1b`, Milvus; "a current agent-memory use of Milvus, distinct from its retired platform-wide vector role." | memsearch, contract | n |
| 23 | 98-103 | 2026-10-17 | agent | Memsearch: fork keeps journals and indexer on desktop; hosted MCP exposes "search, expand, recall and status only"; "Indexing exact corrected original file paths replaces obsolete chunks ...; indexing downloaded copies under different absolute paths would create duplicate sources." | memsearch | n |
| 24 | 104-106 | 2026-10-17 | agent | CNF: "Source inspection and a verified local write/readback are required; a memsearch or Docstore update does not update CNF." | cnf | n |
| 25 | 108-111 | 2026-10-17 | agent | "This repository change certifies documentation/source reconciliation only. Per-store mutation receipts and post-cleanup queries determine whether each memory or index has been refreshed." | verification | n |

### docs/CONSIGNATIO-OVERLAY-MIGRATION-2026-09-12.md (2026-09-12)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 8-15 | 2026-09-12 | agent | Overlay import receipt (Consignatio to `projects/consignatio`; since quarantined per MEMORY index). "This is an overlay import, not final cutover." | migration | n |
| 2 | 17-24 | 2026-09-12 | agent | Source HEAD fa4f249a5c9d..., tree 45dffef2..., root import commit 9a5ed627... ; 82-path candidate manifest SHA-256 ad157f47...; 78 files copied SHA-256 3404a0d0... | provenance | n |
| 3 | 37-47 | 2026-09-12 | agent | Four routing/instruction files withheld from mechanical copying ("their paths and authority must be adapted to the monorepo"): AGENTS.md, AGENT_MEMORY.md, Intake/AGENTS.md, Intake/AGENT_MEMORY.md; Intake/AGENT_MEMORY.md "retains the CCC / Intake / Docstore isolation rule" | instructions | n |
| 4 | 61 | 2026-09-12 | agent | "The approval marker was not copied: importing source code must never authorize a corpus transfer." | transfer, requirement | n |
| 5 | 64-69 | 2026-09-12 | agent | "Credentials remain external to Git." | secrets | n |
| 6 | 88-99 | 2026-09-12 | agent | Cutover gates: keep `Consignatio/` intact until owner accepts canonical-path operation; "Do not turn the preserved source into a compatibility junction while a remote task may still reference its paths."; "Any later source retirement must be a recoverable move to `to_be_deleted/` and remains owner-controlled." | cutover, deletion-rule | n |

### docs/D12-FINAL-ACCEPTANCE-PACKET-2026-09-23.md (2026-09-23)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 4 | 2026-09-23 | agent (Codex D12 reviewer) | "Decision: HOLD the Propria whole-system release." No common candidate/profile binds deployed images, schemas, config, source versions, native behavior, recovery | release-gate | n |
| 2 | 6 | 2026-09-23 | agent | Proof levels: SPEC, SOURCE_STATIC, narrow DEPLOYED; "NATIVE, whole-profile RESTORE, and RELEASE are not proven." | acceptance, proof-levels | n |
| 3 | 25-35 | 2026-09-23 | agent | Probata PRs #29-#35 each HOLD: Python Validate red, mandatory live integration skipped; Go toolchain mismatch `.github/workflows/validate.yml` 1.25.7 vs `modules/engine/go.mod` 1.26.6 ("pin the effective downloaded toolchain and build image before W30") | ci, toolchain | n |
| 4 | 39-47 | 2026-09-23 | agent | Service/receipt map per family (Probata API/worker/tool runtime/Docstore; Proffer/parser/gateway; Workbench Coolify app xjbuo6drbwjfby75lalk8bk7; Intake hosted-engine dbae59tufgs5zqvb7ym9fozk; Advocatio gvghzivfmctev8dloetfssnj; FL-MCP; Vestigia/TraceIQ) with required next acceptance | services, acceptance | y (Vestigia standalone) |
| 5 | 57 | 2026-09-23 | agent | W13: "Exact named workflow succeeds and denies/fails safely from real entrypoint; independent fixture and bounded approved real sample; browser and native separate; no lost member or scope escape." | acceptance W13 | n |
| 6 | 58 | 2026-09-23 | agent | W18: "UTF/quoted-newline CSV, XML/MMS, nested malformed packages, null/truncated enrichment, unchanged rerun, crash/resume and counted coverage under measured limits." | acceptance W18 | n |
| 7 | 59 | 2026-09-23 | agent | W28 geo parked: "Do not silently elevate parked geo into a release prerequisite." | acceptance W28 | y (Vestigia/geo parked) |
| 8 | 60 | 2026-09-23 | agent | W29: backup manifest plus independent isolated restore of source, PostgreSQL histories, both Surreal roles, search and Legal; keys/config by role; "semantic identity/approval/version parity, user-flow reopen, compatibility rollback and alert test." | acceptance W29, backup | n |
| 9 | 61 | 2026-09-23 | agent | W30: fresh clone/bootstrap, complete child/submodule resolution, exact toolchain/lock/vendor/image/schema/contract/config manifest, isolated deployment, provenance readback | acceptance W30 | n |
| 10 | 62 | 2026-09-23 | agent | W31: "Optional cache/coordination role only with approved measured benefit, authority boundary, loss/rebuild/isolation test. No new cache/DB is a baseline prerequisite." | acceptance W31 | n |
| 11 | 63 | 2026-09-23 | agent | W33: named profile, full linked W13/W29/W30 receipts, no critical gap, owner decision, exact artifacts/signatures, post-deploy readback | acceptance W33 | n |
| 12 | 64 | 2026-09-23 | agent | W34: numeric scratch reserve, per-lease admission, concurrency/retry/expansion/output caps; oversize refusal, same-key replacement, disk-full, duplicate seal, crash recovery, multi-worker accounting | acceptance W34 | n |
| 13 | 65 | 2026-09-23 | agent | CP14: "Exact-profile recovery and conformance with native/authorized live checks, key access, projection rebuild and owner attestation. A green isolated test or prior backup is insufficient." | acceptance CP14 | n |
| 14 | 67 | 2026-09-23 | agent | CANON A01-A22 `specification_not_executed`; "canon's first useful slice (§26, line 678) still requires screenshot/text search, source reopening, one workspace, both promotion entrypoints, legal readback and private timeline export before that slice is called working." | acceptance, first-slice | n |
| 15 | 71 | 2026-09-23 | agent | Recovery inputs: versioned B2 source bytes, PostgreSQL records, derivation/model/config versions, released package bytes, separately recoverable keys. "Surreal #1 and #2, Weaviate, Neo4j/temporal views and browser caches are projections only if all authored choices and source links can be rebuilt without loss. Reprocessing creates a new derivation version when parser/OCR/embedding identity changes." Retention/RPO/RTO/scratch reserve "not approved or measured" | recovery, contract | y (Weaviate, Neo4j) |
| 16 | 73 | 2026-09-23 | agent | "Record names, owner, scope, rotation/readback method and redacted config digest; never put values in this packet or a CI artifact." | secrets | y (Authentik ingress named) |
| 17 | 77 | 2026-09-23 | agent | "No owner-approved release profile ID or inclusion/exclusion matrix was found. Therefore no exact release profile currently passes." Profile record must name immutable `profile_id`, scope, services, A01-A22 applicability, flags, ingress, data mode, schema snapshot, digests, backup/restore target, rollback, owner decision ref | release-profile, contract | n |
| 18 | 81-85 | 2026-09-23 | agent | Release priorities P0: R2 entitlement + REAL human identity ingress + D08 producer; reconcile D00 child/build map; resolve formatter baseline files; execute W13/W18/W34; W29 restore then W33 | release-gate | n |
| 19 | 87 | 2026-09-23 | agent | "Use D12_EVIDENCE_RECEIPT_TEMPLATE.json for each execution: exact candidate and profile, input/fixture authority, command/environment, observed success and fault behavior, limits, artifact hashes, readback, independent reviewer and owner decision." | acceptance, receipt | n |

### docs/D13-LEGAL-REFERENCE-QUALITY-PACKET-2026-09-23.md (2026-09-23)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 4 | 2026-09-23 | agent (Codex) | "guide publication remains PUBLICATION BLOCKED." | legal-guide, release-gate | n |
| 2 | 8 | 2026-09-23 | agent | `audit_sources`: six VERIFIED_PRIMARY source identities (MCR ch 3 and 7; MC 416; CC 379; FOC 68 instructions; MDHHS CPS process), `MCL-722` PROVISIONAL_CURRENCY_NOT_CLEARED. Status vocabulary: VERIFIED_PRIMARY, CONFLICTED, BLOCKED, PROVISIONAL_CURRENCY_NOT_CLEARED | legal-status-enum, contract | n |
| 3 | 11 | 2026-09-23 | agent | "the quoted-text/hash field is not captured, never a placeholder digest." | legal-citation | n |
| 4 | 17-24 | 2026-09-23 | agent | Verified claims D13-P01..P08: MCR 7.204(A)(1)(d) appeal-time trigger; MCR 7.205(A)(4) delayed application; MC 416 cites MCL 722.1206 and 722.1209 not 722.1205; CC 375 / CC 379 purposes; FOC 68 contains Notice of Hearing; MCR 3.207(B)(1) vs MRE 901; MRE 901(b)/902(4),(11); MCR 3.215(E)(4)-(5) 21-day objection | legal-reference | n |
| 5 | 30-35 | 2026-09-23 | agent | Unsupported guide claims (CONFLICTED): "filing it does not extend the appeal deadline" (A-master-deadline-table.md:50); MC 416 / MCL 722.1205; notice on FOC 60; "self-captured items need live MRE 901 testimony"; MRE 901 as ex parte authority (BLOCKED) | legal-guide | n |
| 6 | 39-42 | 2026-09-23 | agent | Currency gaps: statutes MCL 722.1206/.1209, 552.507 unfetched; no case treatment audit for Hayes, Duperon, Pierron, Shade, Vodvarka, Sullivan, Fisher, AFT Michigan; "Seeded Advocatio case entries with `packet:` snapshot labels are not validated snapshots." | legal-currency | n |
| 7 | 46 | 2026-09-23 | agent | Deadline conflict: MCR 3.215(E)(4) served, MCL 552.507(4) made available, alleged Genesee mailed; "do not prescribe an invented operative trigger or date" | legal-deadline | n |
| 8 | 52-56 | 2026-09-23 | agent | Required corrections: keep preserved editions read-only; per-proposition row with exact text, issuer/class, official URL, pinpoint, effective date, verification date, quote or captured-copy hash, fit, limits, one status; "Any date calculator must refuse missing trigger facts"; "reject authority reliance when source snapshot, currentness, exact citation pin and status are missing; source-only `packet:` strings cannot satisfy the verified snapshot contract." | legal-citation, contract | n |

