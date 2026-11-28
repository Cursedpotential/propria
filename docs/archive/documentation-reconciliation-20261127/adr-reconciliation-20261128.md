# ADR reconciliation ledger — 2026-11-28

Archive-only audit. The current register is `docs/decisions/README.md`. This is a topic/authority disposition, not a claim that every original field-level clause or migration has been fully verified. Recover remaining exact contracts under the indicated tasks; never reload an entire historical decision as active instructions. The live read below is read-only; row status is observed, not approval. No live status, projection, index or database mutation is implied.

## Docstore records (101 returned)

| Number | Exact record ID | Prior status | Title | Reconciliation |
|---|---|---|---|---|
| 1 | adr:legacy_5a411611fae32f0c5e9f0c63e7a848eb | deprecated | harness decision 79d23c10 | Deprecated harness record; retain history only |
| 2 | adr:legacy_613a8f077f216210f519555199a1f095 | deprecated | harness decision 1ea94656 | Deprecated harness record; retain history only |
| 3 | adr:legacy_bb098710b6258f4f874e3c8acb47607f | proposed | Legal OS — Feature Decision Matrix | Legal feature matrix: historical design input; TASK-38 |
| 4 | adr:legacy_bc680d69e35105f20f51875860d2a6c5 | deprecated | harness decision 6eedf438 | Deprecated harness record; retain history only |
| 5 | adr:legacy_56df90d7fcb77316aea5349f2ccdef7d | proposed | Decision: the catalog is the source of truth across all chats | External catalog authority replaced by Holdings; TASK-24 |
| 6 | adr:legacy_c733d7a7eb853cb12825fbbd7b46e611 | proposed | consignatio/docs/decisions/2026-09-16-recovery-dump-extraction-exception.md | Specific recovery exception; no general destructive authority; TASK-25 |
| 7 | adr:legacy_919ea9b2e13c89b5a9ff06645217cc94 | proposed | ADR-0001: Build fresh from the Agno skeleton; abandon the v1 repo | Probata ADR-0001: Retired Agno skeleton; reuse existing owned modules and mature internals (PRP-004). |
| 8 | adr:legacy_184f263bc867fbd3d4fa4394cb268d43 | proposed | ADR-0002: Native Agno HITL (requires_confirmation + continue_run); approval_request is the audit record | Probata ADR-0002: Retired Agno pause machinery; retain exact run identity and durable reviewed actions (PRP-002, TASK-15/22). |
| 9 | adr:legacy_637f2f49ec094da1c73601c5eb837af8 | superseded | ADR-0003: PostgreSQL 18 (native uuidv7), pgvector-only, no DuckDB; FalkorDB deferred | Probata ADR-0003: Retired PG-only/no-DuckDB topology; current PRP-003. |
| 10 | adr:legacy_28e0ee3b84d1822b3fba8a12a1338728 | superseded | ADR-0004: Memory = native LearningMachine; no hand-rolled learned_knowledge table | Probata ADR-0004: Retired LearningMachine authority; separate developer memory and reviewed knowledge (PRP-003/004). |
| 11 | adr:legacy_4a4be5674628f9422d76fec3e3fcb2a3 | proposed | ADR-0005: Context Providers as the source-access layer (ports-and-adapters) | Probata ADR-0005: Retain scoped source adapters, read/write isolation and provenance; old Agno provider wiring retired (PRP-002). |
| 12 | adr:legacy_0220f1d1aefe1177769e4da0e1b4303a | superseded | ADR-0006: Two-layer team topology — root Router (route) over coordinate families | Probata ADR-0006: Retired router/team hierarchy; current scoped services and agent coordination (PRP-002/004). |
| 13 | adr:legacy_521b000e12c95dc776c0bef944e3b733 | proposed | ADR-0007: Incorporate n8n + Cloudflare R2; R2 = blob/object landing zone | Probata ADR-0007: R2 primary and old n8n topology retired; current storage authority and actual n8n reconciliation (PRP-003, TASK-27). |
| 14 | adr:legacy_578e4e2846d0511ef18da6fcb7fba3c4 | superseded | ADR-0008: Provider-agnostic model factory, no hard default, pinned IDs | Probata ADR-0008: Retain configured provider abstraction, versioned models and structured-output tests; no old defaults (TASK-37). |
| 15 | adr:legacy_64d8c42ef2dc0d0f0afedf52e41c0363 | proposed | ADR-0009: Build and run on the OVH Debian VPS; author locally and sync over SSH | Probata ADR-0009: Retain VPS-only execution; old paths/hosts not authority (engineering standards). |
| 16 | adr:legacy_fd34c047fc23e7606e02ba88bd87c8f4 | proposed | ADR-0010: Per-task embeddings = one vector collection per embedder; raw docs are the source of truth | Probata ADR-0010: Retain embedder identity/dimension and safe rebuild/swap; old collection/model pins not authority (PRP-003, TASK-37). |
| 17 | adr:legacy_61d27d049018302d5512f023fd6ed236 | proposed | ADR-0011: NVIDIA NIM is the MVP provider; embedder dimension contract = text 2048-d / code 4096-d | Probata ADR-0011: Retain model/version/dimension verification, not historical NIM default or dimensions (TASK-37). |
| 18 | adr:legacy_4625e54ea908287fef8b386bb05e063b | proposed | ADR-0012: Phase 0 Decisions Locked | Probata ADR-0012: Old phase-zero package/settings/PG/defaults superseded; carry actual scoped requirements through PRP-004/37. |
| 19 | adr:legacy_33a86dc5821f20cf079875b30b6079ea | proposed | ADR-0013: Adopt pg_duckdb in a custom PG18 image (supersedes ADR-0003's no-DuckDB stance) | Probata ADR-0013: Historical custom PG extension image; current PG operational and separate DuckDB boundaries (TASK-15/24). |
| 20 | adr:legacy_c166c939542babf9ec3c7da582914025 | superseded | ADR-0014: Pull Graphiti temporal memory forward on Neo4j (not FalkorDB) | Probata ADR-0014: Retired Neo4j/Graphiti graph engine (PRP-003). |
| 21 | adr:legacy_22cd4a22880eb5b8ae8a36c9fe839c4f | superseded | ADR-0015: LiteLLM gateway; Ollama Cloud is the primary LLM, NVIDIA NIM = embed/rerank/backup | Probata ADR-0015: Historical gateway/model defaults; LiteLLM current, routes verified separately (TASK-37). |
| 22 | adr:legacy_9a5acf69047c978eb9ad7198c36390f9 | proposed | ADR-0016: Consolidated tool containers (platform-tools / sandbox / gateway) + Kasm desktop | Probata ADR-0016: Retain isolated least-privilege tools; obsolete container topology not governing (TASK-27). |
| 23 | adr:legacy_62e64487e4330793dd052ad29f3bb5e3 | proposed | ADR-0017: Evidence processing = polyglot orchestration mesh (custody → workflows → atomic tools) | Probata ADR-0017: Retain atomic tools, bounded retry and orchestration; custody-first and Agno retired (PRP-002). |
| 24 | adr:legacy_4a782130a08154af4195e99ef9f66989 | proposed | ADR-0018: Bitemporal evidence memory + disclosure-tier (the multi-pass cognition substrate) | Probata ADR-0018: Retain distinct actual/known/recorded clocks; no old graph/walk execution (analysis graph, TASK-23/30). |
| 25 | adr:legacy_9197fe494fd8532522a21ac73d7c1b80 | proposed | ADR-0019: Three agent families — add the AI Legal Team (Part 3) | Probata ADR-0019: Retired three-family orchestration; retain distinct legal scope (TASK-38). |
| 26 | adr:legacy_58530a28163c1a14de9fabba09e44bc8 | superseded | ADR-0020: Multi-domain knowledge engine — domain-separated, any-agent queryable | Probata ADR-0020: Retired domain-partitioned vector topology; retain scoped search and data separation (PRP-003). |
| 27 | adr:legacy_86ee7cf43cee51502603cb0885cfaf08 | proposed | ADR-0021: Engineering conventions — no-stub discipline, harness-first tests, embedder/secret fixes | Probata ADR-0021: Retain no stubs, explicit debt, tests and correct embeddings; obsolete implementation pins retired (PRP-004, TASK-37). |
| 28 | adr:legacy_508c0cc4d65b80763261f224a7754a06 | proposed | ADR-0022: The wiki is a comprehensive, living, dual-purpose (AI + human) knowledge base | Probata ADR-0022: Retain maintained documentation and dual human/agent access; no all-history preload (PRP-004, TASK-33). |
| 29 | adr:legacy_df62bf314aa8670eed38ebe511c67b4d | superseded | ADR-0023: Universal exposure — API-first, MCP-wrapped | Probata ADR-0023: Retain API/MCP exposure through ContextForge, progressive discovery; verify actual supported wrapper (PRP-002). |
| 30 | adr:legacy_8b156b0322057d3afceaa5d12c34cf74 | superseded | ADR-0024: SurrealDB as the store / session / Knowledge / memory layer | Probata ADR-0024: Superseded historical Surreal/Agno/Graphiti allocation; PRP-003. |
| 31 | adr:legacy_bf33dd39c276f48b7499ba1cdf77c15d | superseded | ADR-0025: Platform topology — Agno core, IBM ContextForge tool gateway, LiteLLM model gateway | Probata ADR-0025: Retain separate tool and model gateways; retire Agno core (PRP-002). |
| 32 | adr:legacy_b73b69f2fee8d379ce6314c8f8fb5a52 | superseded | ADR-0026: Self-hosted Milvus (Coolify) = shared semantic-search store; off managed EU Zilliz | Probata ADR-0026: Retired shared platform Milvus role; distinct agent memory is separate (PRP-003). |
| 33 | adr:legacy_646bb17107808792fec6fb73842d61f9 | superseded | ADR-0027: Milvus = the platform-wide vector/ANN substrate (Knowledge engine included) | Probata ADR-0027: Retired universal platform Milvus (PRP-003). |
| 34 | adr:legacy_475d32d2ee6b93849ac948ea79ed1ed0 | superseded | ADR-0028: Windmill = CaseBible orchestration substrate (replaces FileFlows); execution layer under Agno | Probata ADR-0028: Retired Windmill orchestration; preserve native integrity and server-side transfer receipts (TASK-24/25). |
| 35 | adr:legacy_cd0aad67e8dcd322fc2a7c65d343a959 | proposed | ADR-0029: CaseBible execution substrate = a dedicated persistent resource on the Agno stack (supersedes Windmill) | Probata ADR-0029: Retired AgentOS/R2/Milvus ingestion topology; bounded job ownership and isolation retained (PRP-002). |
| 36 | adr:legacy_84632fb52ccfe6e45e9c244330a31882 | proposed | ADR-0030: Agno R2 access = pg_duckdb account-wide S3 secret (SQL) + rclone bucket mount (files); creds in Coolify | Probata ADR-0030: Retired account-wide R2 secret; preserve scoped credentials and sandbox isolation (TASK-35). |
| 37 | adr:legacy_5ec91d0af9fb869ff63c57b71b0253cc | superseded | ADR-0031: CaseBible entity / temporal-graph layer = Neo4j + Graphiti, isolated by group_id | Probata ADR-0031: Retired Neo4j/Graphiti evidence graph (PRP-003). |
| 38 | adr:legacy_267ef3740b890b51fec26c1b73ad3cb6 | proposed | ADR-0032: Drop the PG Multicorn FDW federation hub; cross-source reach = pg_duckdb + native drivers | Probata ADR-0032: Retain DuckDB/native-driver access without PG federation hub; current store allocation (PRP-003). |
| 39 | adr:legacy_db284c8a9274c00d3e5adac3388d47de | proposed | ADR-0033: `server/` package layout (Option A repack) | Probata ADR-0033: Retain server domain package boundaries and import-light shared contracts; verify actual code (TASK-27). |
| 40 | adr:legacy_3e5819e3678f4791eba884450786b76e | proposed | ADR-0034: Multi-level custody hashing + signed/timestamped chain of custody | Probata ADR-0034: Retain original file integrity; per-message crypto not mandatory; evidence attestation deferred (TASK-18/31). |
| 41 | adr:legacy_c1e8d0ba1ec6903dfeb6231ad30ac368 | proposed | ADR-0035: Tools sub-namespacing, tool_finder extraction, and the record contract's home | Probata ADR-0035: Retain capability namespaces, gateway separation and import-light server/contracts/records.py; verify actual code (TASK-27). |
| 42 | adr:legacy_9c0b4cfb45ba01b2ac248df320dd10b5 | proposed | ADR-0036: DozerDB multi-database with RBAC-scoped writers (memory vs evidence isolation) | Probata ADR-0036: Retired DozerDB; retain scoped database permissions (TASK-16/35). |
| 43 | adr:legacy_f2412a268eb28d5b737fa779aeaf69d6 | superseded | ADR-0037: Graphiti MCP as a write-enabled ContextForge virtual server | Probata ADR-0037: Retired Graphiti MCP; preserve scoped tool access (PRP-002). |
| 44 | adr:legacy_662112a55e5e2467191c8f4140a1a6b4 | superseded | ADR-0038: Agno agents use Graphiti natively (library); MCP door for GUI clients only | Probata ADR-0038: Retired Agno-Graphiti integration; retain separation of development memory (PRP-003/004). |
| 45 | adr:legacy_81590c2bf2d70f05894cca01a9b07c00 | superseded | ADR-0039: Graphiti extraction LLM — hosted structured-output provider (no local GPU) | Probata ADR-0039: Retain structured-output/privacy/rate constraints; old provider pins retired (TASK-37). |
| 46 | adr:legacy_00c7d65c7cb3aaf395dad7bc55b48cc4 | proposed | ADR-0040: Vector substrate revisit — Weaviate vs pgvector vs keep-Milvus | Probata ADR-0040: Retired Weaviate platform vectors (PRP-003). |
| 47 | adr:legacy_daf719c78fcbefd531a6297a4187a02b | superseded | ADR-0041: Memgraph as an ADDITIVE temporal GraphRAG layer (Neo4j/DozerDB stays) | Probata ADR-0041: Memgraph proposal historical, no revival (PRP-003). |
| 48 | adr:legacy_48a29149292c352eed17559e9644a0c1 | proposed | ADR-0042: Portkey replaces LiteLLM as THE model gateway; LiteLLM retired | Probata ADR-0042: Portkey superseded by current LiteLLM gateway; route verification (TASK-37). |
| 49 | adr:legacy_d587654355b58977bc5c788bc0e947f9 | proposed | ADR-0043 — Semantica as a governed extraction worker (pinned fork); SurrealDB exits the critical path | Probata ADR-0043: Retain source-linked candidate facts/qualified relations; no legacy custody/PG graph topology or generic adjacency (TASK-22/23). |
| 50 | adr:legacy_e9dd54f3426fa2323356579586a18b15 | superseded | ADR-0044: Evidence-vs-Context boundary + forensic transcript data model | Probata ADR-0044: Retain AI context vs evidence and faithful native source; no persistent AI per-message rows (TASK-21/22/31). |
| 51 | adr:legacy_d3d6f32678a874c4c2ad0b94cd94040c | superseded | ADR-0045 — Horizon clocks (visible_from) and the checkpoint-derivation architecture | Probata ADR-0045: Retain actual knowledge cutoff and no import-time inference; replace old horizon schema/walk machinery (TASK-23). |
| 52 | adr:legacy_7bced9e1b6d4764f055728a3c8001d35 | superseded | ADR-0046 — Universal MCP exposure contract (progressive disclosure + horizon binding) | Probata ADR-0046: Retain progressive MCP exact tool schema, pagination, annotations and actionable errors; no old pass-ID walk gate (PRP-002). |
| 53 | adr:legacy_4485cc217604f865accd1e2e66b3f0c5 | proposed | ADR-0047 — Audit-everything ledger (ops.audit_ledger, hash-chained, reads included) | Probata ADR-0047: Retain operational audit receipts and safe logs; evidence hash-chain/all-read requirements pending scoped review (TASK-15/31). |
| 54 | adr:legacy_6c8677dc733d058bf3703c71491370bd | superseded | ADR-0048: Go worker layer = the SBV universal import engine; messaging lane first (Timeline parked) | Probata ADR-0048: Retain native Go parsing where supported; not universal mandatory engine (TASK-19/21). |
| 55 | adr:legacy_0fd633e52f602d7dee1aa6a34065de19 | superseded | ADR-0049: SBV is the universal parsing system — all transcripts, all parsing, mostly Go, repair reachable, SBV GUI retained | Probata ADR-0049: Retain native SBV parser/viewer and scoped alternatives; no universal custody gate (TASK-19/21). |
| 56 | adr:legacy_21f797818968880d576dafb6240226e8 | superseded | ADR-0050: Six-lane knowledge architecture + memory namespaces | Probata ADR-0050: Retired six-lane Weaviate taxonomy, old memory scheme; current scoped stores (PRP-003). |
| 57 | adr:legacy_df3cd0e867707ffeded2135eb862669b | superseded | ADR-0051: The ingest pipeline — SBV parses+previews, extraction is a separate triggered stage, HITL verifies | Probata ADR-0051: Retain bounded parse/extract/verify, source-specific workflows; retire universal custody/PG-CDC gate (TASK-21/22). |
| 58 | adr:legacy_a9d04eeba335ed87d799d9312405824f | superseded | ADR-0052: The PG-CDC spine, end-to-end AI-chat ingest with coverage-based engine split, and Stage-2 extraction (tools, not agents) | Probata ADR-0052: Retain durable delivery and exact source/extraction identity; old PG-CDC/domain architecture superseded (TASK-15/22/23). |
| 59 | adr:legacy_ef15d56212a4af7b5f9277b8b0b84c9e | proposed | ADR-0053: Five-lane chat knowledge ingestion, selective review, and investigation register | Probata ADR-0053: Retain complete native/created work/attachment provenance and scoped review; old lanes/per-turn schema not current (TASK-21/22/23). |
| 60 | adr:legacy_3ba972ddc78058928b4c7c1bb591cef8 | superseded | ADR-0054 — Durable run reports and correlated observability | Probata ADR-0054: Retain durable versioned itemized run reports, retries, errors and safe trace correlation; PG operational authority (TASK-15/27). |
| 61 | adr:legacy_7d1d2bc172a9b8bf86aae98443b02d84 | superseded | ADR-0055 — Matter and CourtCase identity boundary | Probata ADR-0055: Retain single actual case identity; obsolete mode/multi-matter machinery retired (PRP-001, TASK-38). |
| 62 | adr:legacy_d3b6cfd5b92cadd30d1d5a714970ee2b | superseded | ADR-0056 — SurrealDB governed analytical and walk-memory surface | Probata ADR-0056: Retired walk-memory topology; tri-temporal query semantics (TASK-23/30). |
| 63 | adr:legacy_499e1a242a3ab2f92f183b4f7d2830f5 | proposed | ADR-0057 — Claim-centered evidence assembly and established facts | Probata ADR-0057: Retain distinct claims, reviewed immutable revisions and qualified evidence links; formal promotion deferred (TASK-23/31). |
| 64 | adr:legacy_16d86453342448135b3374d23f6e2ddb | proposed | ADR-0058 — Investigation search and behavioral-analysis modes | Probata ADR-0058: Retain frozen investigation scope, separate outward discovery and owner revision as design input; substantive analysis deferred (TASK-30). |
| 65 | adr:legacy_5f31bc2c473f7b5391d01e6adbb6ea15 | proposed | ADR-0059 — First-party and acquired-third-party message projections, source clocks, and resumable walks | Probata ADR-0059: Retain source availability, occurred/known/recorded, device/participant fidelity; old party labels and PG canonical spine retired (TASK-21/23). |
| 66 | adr:legacy_d662ce07184c354e67335c7b4963b577 | proposed | ADR-0060: Maintained Timesketch fork for the personal-case timeline | Probata ADR-0060: Retain timeline, annotation and source-pinned projections; historical Timesketch fork direction not current deployment (TASK-29/30). |
| 67 | adr:legacy_408a156e8f907c2ba4e5ed44ad6d1271 | proposed | ADR-0061: Unified operator shell with bounded capability surfaces | Probata ADR-0061: Retain unified Workbench, native SBV, legal separate, no donor demo as application (PRP-002, TASK-38). |
| 68 | adr:legacy_bcff55f5532dc96e109194b59f14d129 | proposed | ADR-0062: Claim candidates, temporal edges, and the assertion/synthesis layer | Probata ADR-0062: Retain source-attributed immutable claim vs entity vs work product; raw date/grounded edges vs resolved date, unresolved endpoints; old no-review AI publication/additive PG tables superseded by current Brain/graph review (TASK-22/23). |
| 69 | adr:legacy_db53b19dbeff341c5ab85e66de6c4369 | proposed | Architecture Decision Records (ADRs) | Historical Probata ADR navigation |
| 70 | adr:legacy_43c2d9ff83788088fd49cd10a1d3b09c | proposed | DECISION LOG — Agno-MCP-Platform | Historical D-number decision log; clause recovery TASK-11 |
| 71 | adr:legacy_d843d074aeaed421c3aa87d27bcb36df | proposed | Decision: every decision starts at the router root and runs the cross-platform preflight; decisions, docs and ADRs are recorded in the Probata Docstore | Retired blocking preflight; current progressive routing PRP-004 |
| 72 | adr:legacy_a0e7f734cdd01e55f99e45ca9f2f8ddb | proposed | Intake surfaces are native Xplorer panels — the docked-iframe panel was the wrong tool (not a ban on iframes) | Retired Xplorer-specific UI rule; preserve native interaction where applicable |
| 73 | adr:legacy_9e3b4b4adead1be947b5257ec88cbdca | proposed | Metabase deployment receipt — 2026-09-14 | Historical Metabase deployment receipt; no current deployment claim |
| 74 | adr:legacy_6265767e00dacafae764411111cad853 | superseded | Owner Rulings Sheet — 2026-08-09 — ALL RESOLVED | Old owner-ruling sheet; later explicit decisions prevail |
| 75 | adr:legacy_4a7f394c124f379a712b307c3c65a7bc | deprecated | harness decision 5b51b738 | Deprecated harness record; retain history only |
| 76 | adr:legacy_7dc473f131dc24d24a9e1e565ebdd261 | proposed | Owner decision — Propria is the monorepo root | One monorepo retained; current modules paths |
| 77 | adr:legacy_e0c258fb9594eec4cf8538aeadc76712 | proposed | Owner decision — Docstore is the universal Propria documentation plane | Universal documentation access retained; TASK-33/34 |
| 78 | adr:legacy_935515d6050006f0d8fb1d8e848c1e1f | proposed | ADR-0001: Database-centric core with API-first access (CSV pipeline retired) | Geo ADR-0001: Retain durable raw observations and reproducible derived API; current Surreal scope (TASK-29). |
| 79 | adr:legacy_db0f92e9db664c2eb327a14e61f902e1 | proposed | ADR-0002: PostgreSQL + PostGIS + pg_duckdb as the evidence-core engine | Geo ADR-0002: Retired PG/PostGIS/pg_duckdb authority; native geometry/schema reconciliation (TASK-29). |
| 80 | adr:legacy_28427b05166c696d869a3aafaa77b403 | proposed | ADR-0003: Intake discipline and source provenance | Geo ADR-0003: Retain subject/account/export/record separation, overlapping occurrences, explicit unparsed state; no forced content hash (TASK-29). |
| 81 | adr:legacy_8ae0843bafbdef1d3826e19355a94d59 | proposed | ADR-0004: Placement on data-pg with milestone-triggered local backups | Geo ADR-0004: Retain verified backup/restore; old data-pg/local corpus/R2 retired (TASK-29/36). |
| 82 | adr:legacy_5a431c2858ca8b30f51b41f5db2c82aa | proposed | ADR-0005: Verbatim raw ingest + documented derivation layer (event model) | Geo ADR-0005: Retain verbatim raw, versioned derivation examples, exact trace and counts (TASK-29). |
| 83 | adr:legacy_4bb1023de7041ad2d7c703a0bdfca372 | proposed | ADR-0006: Content-hash identity for evidence; surrogates for derivations; serials for display | Geo ADR-0006: Retain deterministic native identity, independent occurrence and display serial not key; no mandatory record crypto (TASK-18/29). |
| 84 | adr:legacy_6149253442aa40b9dd48cd62f67c51d9 | proposed | ADR-0007: Materialized working layer (physical Tier-1 tables, not views) | Geo ADR-0007: Retain rebuildable derived layers, versioning, reconciliation, no overwriting raw (TASK-29). |
| 85 | adr:legacy_3c3da85cae1af7c5e17c04a77ac74957 | proposed | ADR-0008: Dual-clock time + tunable, audited analysis parameters | Geo ADR-0008: Retain UTC/local/Eastern display and audited versioned tunables; reconcile actual definitions (TASK-29). |
| 86 | adr:legacy_8829611ca4c920b9095b281fba65ecda | proposed | ADR-0009: Coordinate representation per layer; multi-device detection carried + upgradeable | Geo ADR-0009: Retain raw coordinate precision and multi-device uncertainty; no mandatory PostGIS (TASK-29). |
| 87 | adr:legacy_94205462ad996456ad3f2656de29391a | proposed | ADR-0010: Built-in job runner, dependency-graph stages, full rebuilds | Geo ADR-0010: Retain dependency graph and rebuild safety; old runner replaced by current operational workflow (TASK-15/29). |
| 88 | adr:legacy_7b02fb389fc6242503ca94cc4b64ea24 | proposed | ADR-0011: 3-source geocoding blueprint; lean cache rows; provider-agnostic road-snapping | Geo ADR-0011: Retain provider plurality, per-provider results, cache provenance, manual overrides; geodata not a vendor (TASK-29). |
| 89 | adr:legacy_e4ae3808db1849437f971a75252ce4bb | proposed | ADR-0012: Analysis first wave (overnight/home-base + anomalies); home_base durability | Geo ADR-0012: Retain visits/overnight/home-base and anomaly calculation contracts, manual place assignments distinct from derived; verify actual current definitions (TASK-29). |
| 90 | adr:legacy_c778d8fa880832c31137ecff3ed3e894 | proposed | ADR-0013: Fresh thin web UI over the API; old UIs mined, not carried | Geo ADR-0013: Retain manual query/annotation/export controls; current Workbench Geo, not old UI (TASK-29). |
| 91 | adr:legacy_09f3303898e6f9e2a58901c803059acd | proposed | ADR-0014: Provider configuration subsystem; no hardcoded credentials | Geo ADR-0014: Retain provider registry and protected credentials; old PG credential table not mandatory (TASK-29/35). |
| 92 | adr:legacy_2daa21988b8861f7e96586924341d7bf | proposed | ADR-0015: Dual-use agent-native workspace (unified surface) | Geo ADR-0015: Retain manual-first dual-use Geo, deterministic query receipts and source-grounded rows; old Graphiti/Agno/UI topology historical (TASK-29). |
| 93 | adr:legacy_385fc159c2ee70c0c3ccd32ba467bbfe | proposed | ADR-0016: Path segmentation, overnight definition, verification scope, "geodata" clarified | Geo ADR-0016: Retain owner overnight rule (cross midnight OR 22:00–08:00 Eastern >1h), waypoint-derived journey bounds, device-conflation defect, uniform provider verification and SI/UTC storage vs imperial/Eastern display; reconcile later implementation and cost/cache details before changes (TASK-29). |
| 94 | adr:legacy_07bc4077aa8e2db3a33ef072ae442149 | proposed | Architecture Decision Records — TraceIQ rebuild | Historical Geo ADR navigation |
| 95 | adr:legacy_d83c1f43a8df8b9a4f50d9429d8fccbf | deprecated | Decision: every decision starts at the router root and runs the cross-platform preflight; decisions, docs and ADRs are recorded in the Probata Docstore | Retired duplicate preflight |
| 96 | adr:propria_0096 | accepted | Forked agent tools are fixed in the fork and live in the private plugin marketplace | Fix tools in owned fork; private plugin marketplace; verify actual current paths (PRP-004) |
| 97 | adr:propria_0097 | accepted | Case PII never enters git; the local working copy keeps it | No case PII in Git; retain privacy guard, verify actual implementation (PRP-004) |
| 98 | adr:propria_0098 | accepted | memsearch: one shared watcher outlives sessions; index failures reach the agent | Shared Memsearch watcher and observable failures; separate dev memory (TASK-28) |
| 99 | adr:propria_0099 | proposed | Machine clients authenticate as Authentik service accounts (Bearer JWT), one identity system for people and machines | Old Authentik proposal superseded by Logto direction; preserve access controls (TASK-35) |
| 100 | adr:propria_0100 | accepted | Personal-case as-lived analysis and faithful Go/Temporal extraction | As-lived and faithful source extraction retained; old topology superseded (TASK-21/22/23/30) |
| 101 | adr:propria_0101 | accepted | DECISION RECORD: containers, packages, conversation layers, party and device labels | Atomic packages and native occurrence/device distinctions retained; old marking-only, mandatory extraction/lock, party axes and SuperIndex superseded (TASK-20/21/24) |

## Historical numbered repository ADRs

Each old number maps to its own original file in the verified module archive manifest; do not equate legacy Docstore row numbers with file ADR numbers. These topic dispositions supersede automatic discovery, not applied migration bytes.

| Scope / original number | Retained requirements or supersession |
|---|---|
| Probata 0001 | Retired Agno skeleton; reuse existing owned modules and mature internals (PRP-004). |
| Probata 0002 | Retired Agno pause machinery; retain exact run identity and durable reviewed actions (PRP-002, TASK-15/22). |
| Probata 0003 | Retired PG-only/no-DuckDB topology; current PRP-003. |
| Probata 0004 | Retired LearningMachine authority; separate developer memory and reviewed knowledge (PRP-003/004). |
| Probata 0005 | Retain scoped source adapters, read/write isolation and provenance; old Agno provider wiring retired (PRP-002). |
| Probata 0006 | Retired router/team hierarchy; current scoped services and agent coordination (PRP-002/004). |
| Probata 0007 | R2 primary and old n8n topology retired; current storage authority and actual n8n reconciliation (PRP-003, TASK-27). |
| Probata 0008 | Retain configured provider abstraction, versioned models and structured-output tests; no old defaults (TASK-37). |
| Probata 0009 | Retain VPS-only execution; old paths/hosts not authority (engineering standards). |
| Probata 0010 | Retain embedder identity/dimension and safe rebuild/swap; old collection/model pins not authority (PRP-003, TASK-37). |
| Probata 0011 | Retain model/version/dimension verification, not historical NIM default or dimensions (TASK-37). |
| Probata 0012 | Old phase-zero package/settings/PG/defaults superseded; carry actual scoped requirements through PRP-004/37. |
| Probata 0013 | Historical custom PG extension image; current PG operational and separate DuckDB boundaries (TASK-15/24). |
| Probata 0014 | Retired Neo4j/Graphiti graph engine (PRP-003). |
| Probata 0015 | Historical gateway/model defaults; LiteLLM current, routes verified separately (TASK-37). |
| Probata 0016 | Retain isolated least-privilege tools; obsolete container topology not governing (TASK-27). |
| Probata 0017 | Retain atomic tools, bounded retry and orchestration; custody-first and Agno retired (PRP-002). |
| Probata 0018 | Retain distinct actual/known/recorded clocks; no old graph/walk execution (analysis graph, TASK-23/30). |
| Probata 0019 | Retired three-family orchestration; retain distinct legal scope (TASK-38). |
| Probata 0020 | Retired domain-partitioned vector topology; retain scoped search and data separation (PRP-003). |
| Probata 0021 | Retain no stubs, explicit debt, tests and correct embeddings; obsolete implementation pins retired (PRP-004, TASK-37). |
| Probata 0022 | Retain maintained documentation and dual human/agent access; no all-history preload (PRP-004, TASK-33). |
| Probata 0023 | Retain API/MCP exposure through ContextForge, progressive discovery; verify actual supported wrapper (PRP-002). |
| Probata 0024 | Superseded historical Surreal/Agno/Graphiti allocation; PRP-003. |
| Probata 0025 | Retain separate tool and model gateways; retire Agno core (PRP-002). |
| Probata 0026 | Retired shared platform Milvus role; distinct agent memory is separate (PRP-003). |
| Probata 0027 | Retired universal platform Milvus (PRP-003). |
| Probata 0028 | Retired Windmill orchestration; preserve native integrity and server-side transfer receipts (TASK-24/25). |
| Probata 0029 | Retired AgentOS/R2/Milvus ingestion topology; bounded job ownership and isolation retained (PRP-002). |
| Probata 0030 | Retired account-wide R2 secret; preserve scoped credentials and sandbox isolation (TASK-35). |
| Probata 0031 | Retired Neo4j/Graphiti evidence graph (PRP-003). |
| Probata 0032 | Retain DuckDB/native-driver access without PG federation hub; current store allocation (PRP-003). |
| Probata 0033 | Retain server domain package boundaries and import-light shared contracts; verify actual code (TASK-27). |
| Probata 0034 | Retain original file integrity; per-message crypto not mandatory; evidence attestation deferred (TASK-18/31). |
| Probata 0035 | Retain capability namespaces, gateway separation and import-light server/contracts/records.py; verify actual code (TASK-27). |
| Probata 0036 | Retired DozerDB; retain scoped database permissions (TASK-16/35). |
| Probata 0037 | Retired Graphiti MCP; preserve scoped tool access (PRP-002). |
| Probata 0038 | Retired Agno-Graphiti integration; retain separation of development memory (PRP-003/004). |
| Probata 0039 | Retain structured-output/privacy/rate constraints; old provider pins retired (TASK-37). |
| Probata 0040 | Retired Weaviate platform vectors (PRP-003). |
| Probata 0041 | Memgraph proposal historical, no revival (PRP-003). |
| Probata 0042 | Portkey superseded by current LiteLLM gateway; route verification (TASK-37). |
| Probata 0043 | Retain source-linked candidate facts/qualified relations; no legacy custody/PG graph topology or generic adjacency (TASK-22/23). |
| Probata 0044 | Retain AI context vs evidence and faithful native source; no persistent AI per-message rows (TASK-21/22/31). |
| Probata 0045 | Retain actual knowledge cutoff and no import-time inference; replace old horizon schema/walk machinery (TASK-23). |
| Probata 0046 | Retain progressive MCP exact tool schema, pagination, annotations and actionable errors; no old pass-ID walk gate (PRP-002). |
| Probata 0047 | Retain operational audit receipts and safe logs; evidence hash-chain/all-read requirements pending scoped review (TASK-15/31). |
| Probata 0048 | Retain native Go parsing where supported; not universal mandatory engine (TASK-19/21). |
| Probata 0049 | Retain native SBV parser/viewer and scoped alternatives; no universal custody gate (TASK-19/21). |
| Probata 0050 | Retired six-lane Weaviate taxonomy, old memory scheme; current scoped stores (PRP-003). |
| Probata 0051 | Retain bounded parse/extract/verify, source-specific workflows; retire universal custody/PG-CDC gate (TASK-21/22). |
| Probata 0052 | Retain durable delivery and exact source/extraction identity; old PG-CDC/domain architecture superseded (TASK-15/22/23). |
| Probata 0053 | Retain complete native/created work/attachment provenance and scoped review; old lanes/per-turn schema not current (TASK-21/22/23). |
| Probata 0054 | Retain durable versioned itemized run reports, retries, errors and safe trace correlation; PG operational authority (TASK-15/27). |
| Probata 0055 | Retain single actual case identity; obsolete mode/multi-matter machinery retired (PRP-001, TASK-38). |
| Probata 0056 | Retired walk-memory topology; tri-temporal query semantics (TASK-23/30). |
| Probata 0057 | Retain distinct claims, reviewed immutable revisions and qualified evidence links; formal promotion deferred (TASK-23/31). |
| Probata 0058 | Retain frozen investigation scope, separate outward discovery and owner revision as design input; substantive analysis deferred (TASK-30). |
| Probata 0059 | Retain source availability, occurred/known/recorded, device/participant fidelity; old party labels and PG canonical spine retired (TASK-21/23). |
| Probata 0060 | Retain timeline, annotation and source-pinned projections; historical Timesketch fork direction not current deployment (TASK-29/30). |
| Probata 0061 | Retain unified Workbench, native SBV, legal separate, no donor demo as application (PRP-002, TASK-38). |
| Probata 0062 | Retain source-attributed immutable claim vs entity vs work product; raw date/grounded edges vs resolved date, unresolved endpoints; old no-review AI publication/additive PG tables superseded by current Brain/graph review (TASK-22/23). |
| Geo 0001 | Retain durable raw observations and reproducible derived API; current Surreal scope (TASK-29). |
| Geo 0002 | Retired PG/PostGIS/pg_duckdb authority; native geometry/schema reconciliation (TASK-29). |
| Geo 0003 | Retain subject/account/export/record separation, overlapping occurrences, explicit unparsed state; no forced content hash (TASK-29). |
| Geo 0004 | Retain verified backup/restore; old data-pg/local corpus/R2 retired (TASK-29/36). |
| Geo 0005 | Retain verbatim raw, versioned derivation examples, exact trace and counts (TASK-29). |
| Geo 0006 | Retain deterministic native identity, independent occurrence and display serial not key; no mandatory record crypto (TASK-18/29). |
| Geo 0007 | Retain rebuildable derived layers, versioning, reconciliation, no overwriting raw (TASK-29). |
| Geo 0008 | Retain UTC/local/Eastern display and audited versioned tunables; reconcile actual definitions (TASK-29). |
| Geo 0009 | Retain raw coordinate precision and multi-device uncertainty; no mandatory PostGIS (TASK-29). |
| Geo 0010 | Retain dependency graph and rebuild safety; old runner replaced by current operational workflow (TASK-15/29). |
| Geo 0011 | Retain provider plurality, per-provider results, cache provenance, manual overrides; geodata not a vendor (TASK-29). |
| Geo 0012 | Retain visits/overnight/home-base and anomaly calculation contracts, manual place assignments distinct from derived; verify actual current definitions (TASK-29). |
| Geo 0013 | Retain manual query/annotation/export controls; current Workbench Geo, not old UI (TASK-29). |
| Geo 0014 | Retain provider registry and protected credentials; old PG credential table not mandatory (TASK-29/35). |
| Geo 0015 | Retain manual-first dual-use Geo, deterministic query receipts and source-grounded rows; old Graphiti/Agno/UI topology historical (TASK-29). |
| Geo 0016 | Retain owner overnight rule (cross midnight OR 22:00–08:00 Eastern >1h), waypoint-derived journey bounds, device-conflation defect, uniform provider verification and SI/UTC storage vs imperial/Eastern display; reconcile later implementation and cost/cache details before changes (TASK-29). |

## Remaining checks

- All existing non-numbered decision bodies remain traceable by the file-disposition ledger. Preserve narrow source-specific exceptions rather than generalizing them.
- Keep currently valid constraints extracted into the specifications and scoped contracts. TASK-11 tracks residual clause review; TASK-16/23/29 track actual schema and analytic obligations.
- TASK-33/34/65 must reconcile existing live ADR identities, generated projections, and default retrieval; exclude history from current authority without dropping original records. Do not run a full index or source retraction until the exact replacement/recovery plan is reviewed.
