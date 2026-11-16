> Current candidate: **0.3.1a1**, not production-validated. See [SurrealKV validation](SURREALKV_VALIDATION.md) for the latest corrections and gates. Earlier version sections below are retained history.

# Capability / Implementation Matrix — 0.1.0

**States:** `RUNNABLE` implemented and exercised with synthetic tests; `IMPLEMENTED / UNVERIFIED` implemented but not tested against live service or optional dependency; `PARTIAL` has working core but important target behavior remains; `PLANNED` seam/interface only.

| Module | State | Proven / remaining |
|---|---|---|
| Logical container grouping | RUNNABLE | Whole phone-file groups, Google multipart ZIP candidate series, source-scoped Facebook/Snapchat; ambiguous across-root association still reviewable |
| Phone provider | RUNNABLE | One package per number set (ZIP, TXT, PDF, contact folder with its attachments) from names and the ZIP central directory; the transcript is not read (HARD RULES, 2026-11-16) |
| Snapchat provider | RUNNABLE / PARTIAL | One package per file or folder with its dependents (HARD RULES, 2026-11-16 02:05): each json/ and html/ file, an HTML page with its subpage folder, memories/ whole; chat_history.json is one package; root/chat/snap/Memories index coverage as counts; no record or username read beyond the account.json prefix. Exact media linkage belongs to processing |
| Facebook provider | RUNNABLE | One package per thread folder with its JSON, HTML and media, per activity folder, loose root file or ZIP, from names only (HARD RULES, 2026-11-16 02:05); media-only folders flagged; no message_N.json opened |
| Google Takeout provider | RUNNABLE / PARTIAL | Parts stitched into one candidate container; each ZIP part one whole package with products named from its central directory; extracted trees one package per product folder; whole-export index checked (HARD RULES, 2026-11-16 02:05). Full account numeric-ID parser, damaged ZIP recovery, filename-mangle heuristics and multi-volume mapping by UUID remain to expand |
| Generic unknown | RUNNABLE | No forced type/identity |
| Local storage | RUNNABLE | Symlink guards, read-only listing, exclusive writes, ZIP member inspection |
| S3/B2/R2 source | RUNNABLE with fake client; LIVE UNVERIFIED | boto3 API, full paginator, bounded-range seek ZIP; actual B2/R2 credentials and production semantics not validated here |
| Google Drive source | IMPLEMENTED / UNVERIFIED | ADC read-only folder walker and bounded small fetch; no large file streaming, fake service test required |
| PostgreSQL catalog | IMPLEMENTED / UNVERIFIED | preapproved SELECT and server-side cursor, read-only; live schema mapping not negotiated yet |
| Parquet catalog | IMPLEMENTED / UNVERIFIED | PyArrow optional; cannot exercise until dependency installed |
| DuckDB catalog | IMPLEMENTED / UNVERIFIED | DuckDB read Parquet; package not installed in build environment |
| SuperIndex adapter | PARTIAL | Function-based plug-in into existing MCP/HTTP reader; no actual tool contract configured |
| Source catalog-only detection | RUNNABLE / PARTIAL | Phone, Facebook, Snapchat, Takeout and SMS candidates from the same names-only boundary functions the detectors use; Takeout ZIP parts are whole packages without product names (no bytes read) |
| Manifest JSON + YAML | RUNNABLE | Only kept packages registered; container inventory includes all source objects; stable IDs and external-only sidecars |
| Parquet inventory | IMPLEMENTED / UNVERIFIED | PyArrow-backed generator; if PyArrow absent honest JSONL fallback; do not claim Parquet generated |
| Cross-export comparison | RUNNABLE / PARTIAL | Snapshot JSON record hashes for Snapchat/Facebook; exact native IDs, multi-file HTML comparison and edit/deletion analysis not complete |
| Bulk triage | RUNNABLE | Keep/Exclude/Priority/Review by counterpart or display-name; group participant safeguard and thread override; policy applied in current scan, no DB persistence |
| Rule Studio | PARTIAL | scoped positive/negative proposal, evaluation and approval; **no persistent detector policy application/reclassification service yet** |
| Provider SDK/plugin registry | RUNNABLE | Builtin JSON manifest validation and opt-in external registration; plugin template generator |
| Local Vault copy/receipt | RUNNABLE | Copy-only, SHA verification, repeat check and receipt history; no delete |
| Remote B2 Vault promotion | PLANNED | Source S3 read works, remote bulk multipart and guarded destination copy not in CLI |
| Integrity recover/repair | PLANNED | Only issue/verification outputs now; no archive repair/mutation |
| Propria API/PG/Temporal/Surreal integration | PLANNED | Standalone project until owner approves;
| Web UI | PLANNED | CLI/roster only; use future design UI for bulk selection and indexed package navigator |

## Validation environment

Tested with Python 3.13.5 and pytest. The build environment already contained PyYAML and boto3, but not DuckDB/PyArrow, and PyPI DNS access failed during installation attempts. Therefore tests for the optional native Parquet projection and the live PostgreSQL, Drive, S3/R2/B2 connections cannot honestly be marked complete. A package marked `RUNNABLE` only claims the precise behavior stated in its row; it does **not** assert complete production readiness.

## Build completion threshold

Core CLI, source-safe logic, independent provider plugins, schema definitions, test fixtures, manifests and documentation are delivered in this kit. Production readiness requires live storage/account permissions, source catalog/reader contract mapping, additional corpus tests, optional analytics installation, security review, and an owner-approved integration/release.

## v0.3.0 local-first workspace and UI extension (2026-11-01)

| Module | Implemented code | Verified here | Remaining gate |
|---|---|---|---|
| `workspace.py` configurable Surreal adapter | yes | injected v3-compatible fake client tests | actual SurrealKV/native driver and hosted-server smoke |
| `api.py` Unit API | yes | FastAPI TestClient (real HTTP routes) | deployed gateway auth/network |
| `publisher.py` platform transport | yes | fake gateway matching-hash receipt, refusal to send without approval | real platform importer schema contract/ack |
| `web/` TanStack Router/Query/Table UI | React/TS source | TypeScript parse/syntax validation | npm install, TypeScript typecheck and browser/Vite build |
| Workspace state migration | explicit snapshot export/import | fake source/destination IDs, receipts, no silent overwrite | real embedded and hosted migration trial |
| Package manifest issuance | JSON/YAML persisted on Keep | FastAPI tests and sidecar ZIP validation | optional Parquet projector in runtime with PyArrow |
| Native Surreal relationship edges | `cs_edge TYPE RELATION`, typed in/out IDs | fake structure verification | real Surreal engine execution |
| UnitBundle v1 export | yes | JSON schema and API tests | Propria Unit importer and PG mapping approval |

**No** Propria repository change, no deployed UI, no production database mutation, no unsupported data-copy claim. Downloadable source contains real code and test fixtures rather than empty stub files.
