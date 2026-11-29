
## receipts/2026-11-10-b2-folder-inventory.md
| :3 | 2026-11-10 | agent (cites owner) | ruling-ref | Scope "exactly the eleven directories Matt named on 2026-11-10 04:35 EST"; nothing moved/written/deleted | b2-inventory |
| :14 | 2026-11-10 | agent | ruling | "Per the 11-05 rule, quarantine placement does not decide what counts — these stay in scope for the catalog and search" (consignatio/intake/_quarantine superseded SMS backups, zero-filled) | quarantine-context |
| :20 | 2026-11-10 | agent | requirement | validation/ = synthetic test fixtures, "Test data — never canonical" | test-fixtures |
| :27-31 | 2026-11-10 | agent | open-decision | "Observations (Claude's, not rulings)": ~60 GB of 145 GB is backup redundancy; devbox-rescued 19 GB is Go build tree | b2-redundancy |

## receipts/2026-11-10-surreal-case-fct-and-junk-cleanup.md
| :3 | 2026-11-10 | agent (quotes owner) | ruling | "Every removal was approved by Matt in chat the same day ("Fct fucking period" 13:30; cleanup list 14:56; "go" 14:50 for the namespace drop). Every non-empty target was exported and checksum-verified in B2 before removal." | fct-removal |
| :9-14 | 2026-11-10 | agent | contract | fct root login removed; admin `propria_admin` (OWNER) defined; surreal-case Coolify bootstrap SURREAL_USER/SURREAL_PASS set to propria_admin; SEARCH_SURREAL_USER propria_admin in deploy/exec.yaml; Proffer ANALYSIS_SURREAL_NAMESPACE/DATABASE -> propria/platform; `validateAnalysisConfig` requires propria/platform; DB login analysis_projection (EDITOR) in propria.platform | surreal-credentials |
| :16 | 2026-11-10 | agent | contract | Admin password at ovh-files /root/.secrets/surreal-case-propria-admin.pass (0600) and ovh-app /data/probata/secrets/search/surreal-case-pass | secrets-location |
| :18 | 2026-11-10 | OWNER (14:56, via agent) | ruling | "Matt 14:56: court filing `documents` STAYS — real plugin" (court_filing_system.documents kept; verification_* dbs dropped) | court-filing-db |
| :35-43 | 2026-11-10 | agent | open-decision | Still open: consignatio.intake (779,075 rows) "Matt has not ruled"; dead SURREALDB_URL -> ovh-data; surreal-ziqumo in-memory container; empty /data/probata/secrets/surreal-case/{user,password}; worker ANALYSIS_GRAPH_ROOT / approved-graph flag unset | surreal-open |

## receipts/2026-11-11-b2-bucket-inventory.md
| :12 | 2026-11-11 | agent | ruling-ref | "The layout rulings are recorded in docs/planning/unity-conversion-20261109/CHAT-CONTEXT.md (owner, 18:30–18:45)" | b2-layout |
| :18-30 | 2026-11-11 | agent (owner rulings) | contract | Destinations: consignatio/ -> `archive/`; propria/ -> `archive/`; propria-vault/ and propria-containers/ -> `vault/`; server-staging, cleanup-archive, server-archives, db_backups, superindex, validation stay (system) | b2-layout |
| :55-68 | 2026-11-11 | agent | requirement | Re-point when folders move: ovh-app mounts /mnt/b2-vault-v1 (vault-v1-mount-ovh-app) and /mnt/b2-casevault; Container Studio scan roots vault-v1/casevault, catalog prefix consignatio/vault/v1/, HOME_ROOT in listing.py; Unity registrations b2_consignatio, b2_propria; Brain file prefix propria-containers/.brain; Unity volumes containers, vault | b2-repoint |
| :70-74 | 2026-11-11 | agent | open-decision | Open before move: hidden old B2 versions double storage; cost of 839,253 server-side copies; confirm exact prefix names `vault/` and `archive/` | b2-move |

## receipts/2026-11-11-chat-infra-completion-report.md
| :11 | 2026-11-11 | agent | acceptance | Brain code fixed (redaction off, LiteLLM route, own namespace, candidates kept) but NOT deployed; Container Studio document store and Brain deploy/packs in progress, not reported done | chat-infra |
| :16-20 | 2026-11-11 | agent | contract | Brain fork: piiRedactionEnabled()/PII_REDACTION_ENABLED setting; CANDIDATE_RETENTION_DAYS accepts 0 (candidates kept); five entity types added; migration 0174_entity_types_personal_history.surql; Container Studio DOCUMENT_DDL gains `tag`/`tagged` tables (edges refuse undeclared fields and foreign tables; allowed record<container|package>) | brain-fork |
| :33-34 | 2026-11-11 | agent (cites rulings) | ruling | Commit msgs: "Rulings 13:57: chunks may move to analysis, whole packages to evidence; Brain uses a dedicated brain-extract LiteLLM route while Ultra is degraded"; "Rulings 13:53-13:54: ELT + Chonkie before the Brain; package is the unit at every stage, whole end to end"; "shape C, Brain on ovh-files, context-only" | chat-context-rulings |
| :41 | 2026-11-11 | agent | acceptance | ovh-files data disk 88% -> 58%; moved folders symlinked to /mnt/b2/cleanup-20261111/... | storage-cleanup |
| :66-72 | 2026-11-11 | agent | open-decision | Known limitations: Brain extraction needs `brain-extract` LiteLLM route (Nemotron Ultra returned garbage); package size per source type (one SMS thread/contact, one Facebook thread, one AI conversation per package) "must be confirmed before real containers are built"; extraction quality on 30B model unproven until pilot (Step 13); migration 0173 unguarded UPSERT | chat-infra-limits |
| :77 | 2026-11-11 | agent | requirement | Pilot (Step 13) "waits ... on the owner's go to build the first real AI-chat containers (Step 7)" | pilot-gate |

## receipts/2026-11-11-ovh-files-cleanup.md
| :7 | 2026-11-11 | agent (cites owner direction) | ruling | "Owner direction: storage is B2 (mounted); nothing stays on servers; agents left temporary processing data on /mnt/data." Each folder copied to B2, rclone check, removed, symlinked | nothing-on-servers |
| :11-12 | 2026-11-11 | agent | contract | /mnt/b2/cleanup-20261111/<original path> == b2:salem-data/server-staging/ovh-files/cleanup-20261111/<original path>; old paths are symlinks | cleanup-layout |
| :63,70-76 | 2026-11-11 | agent | contract | /data/agno archived and linked earlier (owner-approved); Coolify deletions: openobserve, alloy-ovh-app, temporal-workers-consolidated | coolify-deletions |

## receipts/2026-11-11-surreal-case-full-export.md
| :5 | 2026-11-11 | agent | requirement | Verified backup of every database before any schema/version change, "including the pending v3 -> v4 upgrade, which is one-way" | surreal-backup |
| :7,9 | 2026-11-11 | agent | contract | Export at b2:salem-data/db_backups/surrealdb/surreal-case-full-20261111/<namespace>--<database>.surql via HTTP /export as propria_admin; stream straight into rclone rcat (ovh-files /tmp is 12 GiB tmpfs); 11 databases 15,264,885,965 bytes; surreal-analysis (:8479, v4.0.1) separate container | surreal-backup |
| :28 | 2026-11-11 | agent | contract | container_studio.workspace export predates tag/tagged DDL | surreal-backup |

## receipts/2026-11-12-archive-move.md
| :3 | 2026-11-12 | agent (quotes owner) | ruling | "Owner ruling 10:54 EST: "archive = consignatio"" (b2:salem-data/consignatio/ renamed to archive/) | archive-rename |
| :6 | 2026-11-12 | agent | requirement | Do not rename B2 folders via OpenList WebDAV (O: drive): it moves objects one at a time on server; use server-side rclone move --checksum per folder | b2-rename |
| :8-9 | 2026-11-12 | agent | acceptance | A pass needs source empty and every (path,size,sha1) from the before-manifest present at destination; after: consignatio/ lists 0 objects; archive/ 836,780 objects 2,493,826,108,309 bytes | archive-move |
| :26-29 | 2026-11-12 | agent | contract | Unity casevault.index.files refreshed to Delta version 2 (1,544,121 B2 rows, 1,618,692 R2 rows); original_location carried across rename for 688,698 rows; Unity volume casevault.placement.archive at s3://salem-data/archive (volume_id 76edbe7a-5657-4bf3-8809-8467e29ee2ce) | unity-catalog |
| :36-38 | 2026-11-12 | agent | requirement | Keep hidden B2 versions under consignatio/ (stored refs pin old version ids until version-mapped rewrite); Unity volume b2_consignatio to be removed; vectors in propria.index still carry consignatio/ paths, to be mapped through original_location | archive-repoint |
