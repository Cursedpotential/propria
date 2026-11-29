# ST slice C extraction

Columns: n | line | date | who | verbatim quote | tags | dead-system?
(Part 1: pivot-surrealfs-20261028, propria-unified-pivot-20261027.)

### docs/planning/pivot-surrealfs-20261028/COEXISTENCE-PROPOSAL.md (2026-10-28, Codex H04 agent)
| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-10-28 | agent | "prepared source, not a launch approval or deployment receipt. H04 owns this isolated implementation; the existing Workbench release coordinator assigns the collision-free runtime slot. Shared production starter/worker registration stays parent-owned." | status, ownership | n |
| 2 | 7 | 2026-10-28 | agent | "The production image release also has the unresolved upstream SurrealFS permission-notice finding recorded in backend/third_party/surrealfs." | surrealfs, license, open | n |
| 3 | 15 | 2026-10-28 | agent | "pivot-workspace-proof: real sourceplacementconfig, PG repository, placementio B2 provider, authenticated runtimeapi handler, placement Go workflow/Activities and new workspace Go workflow. Seed creates two small synthetic originals using the actual sourceidentity signer." | test harness | n |
| 4 | 27 | 2026-10-28 | agent | "Candidate API/static mounts are read-only. This combination proves those source components, not a new release image. ... transport to ovh-files must retain digest equality" | image/release | n |
| 5 | 35 | 2026-10-28 | agent | "Existing PostgreSQL 18 ... uses only database probata_placement_test_20261011_01a12983, login placement_fixture_writer_20261028 and NOLOGIN API role source_placement_writer. The writer has no direct table privileges. ... No DDL is in the harness." | pg roles, fixture | n |
| 6 | 41 | 2026-10-28 | agent | "Private credential directory: /data/probata/secrets/workspace-placement-test-20261028/ ... no production token/signing key is reused. No values enter logs or Temporal." | secrets, paths | n |
| 7 | 48 | 2026-10-28 | agent | "Surreal uses only intake/workspaces_fixture_20261028, DB editor workspace_fixture, on the existing 3.3.4 server." | surreal ns/db | n |
| 8 | 51 | 2026-10-28 | agent | "B2 bucket salem-data, sole write prefix validation/propria-pivot-20261028/SourceCorpus/ ... Each synthetic member is below 1 MiB. Originals, every B2 version, DB rows, receipts and logs are retained." | b2 path layout | n |
| 9 | 66 | 2026-10-28 | agent | "Keep existing exact issuer allowlist, audience propria-workbench-api, group propria-machines and signature/expiry checks." (Authentik machine credential + JWKS named l.62-69) | auth | y: Authentik (Logto current) |
| 10 | 77 | 2026-10-28 | agent | "SOURCE_ROOTS_JSON contains only the synthetic B2 prefix. The BFF applies the existing canonical configured-root/key/version predicate to the exact current unit/receipt before either read or dispatch. Its verified middleware subject alone becomes the private workspace actor." | entitlement | n |
| 11 | 82 | 2026-10-28 | agent | "The service token and Temporal access are therefore privileged internal boundaries, not per-user ACLs." | auth boundary | n |
| 12 | 85 | 2026-10-28 | agent | "no placeholder case will be invented. If actual shell readiness requires additional configuration, it must enter the concrete runner review first." | open | n |
| 13 | 91 | 2026-10-28 | agent | "Go queue pivot-surrealfs-proof-20261028-689b-go, Python queue ...-python. Workspace Activity queue comes only from server configuration, never browser input. No pollers on shared proffer-v1 or superindex queues. Workflow execution deadlines are four minutes." | temporal queues | n |
| 14 | 97 | 2026-10-28 | agent | "Candidate listeners on ovh-files only: Go 100.91.190.107:18791, Python 127.0.0.1:18765, actual BFF/static 127.0.0.1:18800. ... Refuse occupied ports, reused container/systemd names, existing outcome files, unexpected source hashes, changed fixture DB principal or any conflicting parent-assigned job." | ports, preflight | n |
| 15 | 103 | 2026-10-28 | agent | "the unchanged servicepeer.FromEnvironment policy admits tailnet direct peers and rejects loopback. No peer-policy override, fake peer or widened CIDR is used." | security | n |
| 16 | 109 | 2026-10-28 | agent | "One finite owned transient cgroup should cap the full run at 3GiB, CPU 200%, TasksMax 256 and 20 minutes. Go/Python self-expire at 15 minutes; driver deadline 10 minutes ... No dependency install during the run." | resource limits | n |
| 17 | 119 | 2026-10-28 | agent | "Never kill by process name, stop shared services, delete profiles or remove containers. ... No host restart/power action." | process hygiene | n |
| 18 | 137 | 2026-10-28 | agent | First checkpoint: "registration and final receipt through actual BFF/Go/PG/Temporal/B2; workspace POST/GET/repeated POST equality through real SurrealFS; both unchanged original hashes and range responses; DEV write refusal." | acceptance | n |
| 19 | 143 | 2026-10-28 | agent | Second checkpoint: "actual browser on VPS: exact package selected, prepare/open, both original previews/downloads, real backend outage/failure retaining last verified view/member, retry, page reload/reopen and unit/revision reset." | acceptance | n |
| 20 | 149 | 2026-10-28 | agent | "Rollback is stopping only these temporary listeners/workers and preserving every fixture and receipt. No source object, PG row or Surreal node is deleted" | rollback | n |
| 21 | 152 | 2026-10-28 | agent | "This workspace slice does not establish conversation extraction, comprehensive created-work extraction, investigation, legal adoption, all-data migration, production cutover or owner acceptance." | scope limit | n |

### docs/planning/pivot-surrealfs-20261028/CORRECTION-RECEIPT.md (2026-10-28)
| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-10-28 | agent | "This additive correction ... is not an application deployment or completion of the owner's entire fresh rebuild." | status | n |
| 2 | 15 | 2026-10-28 | agent | "Known placement DTO revision fields become exact decimal strings at the BFF response boundary before browser JSON parsing. Canonical int64 strings return as exact Python integers to the unchanged Go contract. Unsafe numeric browser JSON, booleans, floats, noncanonical text and overflow are refused." | revision int64 contract | n |
| 3 | 22 | 2026-10-28 | agent | "Workspace selection now retains the previous verified manifest/member/preview on failed reopen or retry, qualifies that view as unconfirmed for the current attempt, accepts only a matching validated response, and isolates unit/revision/receipt/mode changes." | UI behaviour | n |
| 4 | 27 | 2026-10-28 | agent | "Both new credential readers use lstat, regular-file and size checks, no-follow/nonblocking open ... File errors, links, malformed UTF-8 and growth return safe 503 responses without secret disclosure." | secrets reader | n |
| 5 | 31 | 2026-10-28 | agent | "Before workspace GET or POST dispatch, the authenticated Workbench relay rereads exact unit/receipt identity, revision, content, membership, final home and source verification. Every member must pass the existing configured-source-root/key/version predicate. ... browser identity headers are ignored. Actor-private workspace naming alone is not entitlement." | entitlement | n |
| 6 | 38 | 2026-10-28 | agent | "The server-configured Python Activity queue is explicit ... Browser input cannot select it." | queue | n |
| 7 | 41 | 2026-10-28 | agent | "The pinned donor and installed distribution contain no LICENSE/NOTICE. MIT metadata declarations are recorded, but authoritative permission notice/distribution review is unresolved." | license, open | n |
| 8 | 102 | 2026-10-28 | agent | "Still outstanding: actual full API and browser journey; failure/retry/cold reopen and source stream evidence across all real components; authoritative donor notice closure; production placement read/writer composition, registration/config integration, governed application deployment and live acceptance." | open items | n |
Test table l.51-61 and command logs = status, no requirements.

### docs/planning/propria-unified-pivot-20261027/README.md (2026-10-27)
| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-10-27 | agent | "DRAFT PLAN ONLY — no agents launched by creating this branch, no production implementation or deployment." | status | n |
| 2 | 6 | 2026-10-27 | owner (per doc) | "Current owner corrections through 2026-10-27 (this project discussion) supersede older Weaviate/Neo4j or PG-integrated-DuckDB targets." | source priority | y: Weaviate, Neo4j |
| 3 | 9 | 2026-10-27 | owner (per doc) | "Maximum five active build chats, count actual active work, not historical entries." | agent cap | n |
| 4 | 10 | 2026-10-27 | owner (per doc) | "Preserve every selected donor's useful functionality; no silent retirement. Reuse mature code/schema/parsers/extractors and viewer implementation, replace broken wrappers and glue only after parity." | donors | n |
| 5 | 13 | 2026-10-27 | owner (per doc) | "One React/Vite/TanStack-Router Workbench, approved charcoal and blue/slate styling (NO yellow). Open an accepted atomic unit and see useful functional compact cards; clicking opens complete specialized domain module while retaining UnitRef, selected record, source version, filters and scroll position." | UI | n |
| 6 | 13 | 2026-10-27 | owner (per doc) | Cards: "source/B2, metadata/provenance, SurrealFS working files, SBV messaging, RAGFlow chunks, Timesketch chronology, Retab/Extend documents, Synapse intelligence, INITE Brain knowledge, Taro investigation, graph, Dremio collections and workflow activity. No new unrelated app shell or competing generic tool runner." | UI cards | n |
| 7 | 16 | 2026-10-27 | agent | "Original complete source packages at B2 Case Vault, preserve all nested members, native provider version IDs, sidecars, occurrence refs, and source-return behavior." | storage | n |
| 8 | 17 | 2026-10-27 | agent | "PostgreSQL is authoritative for accepted unit IDs, physical source membership, source versions and canonical structured controls; proposals are NOT acceptance." | PG authority | n |
| 9 | 18 | 2026-10-27 | agent | "CocoIndex observes local folders and B2 object versions incrementally; OpenList WebDAV is a read-only access/preview alias, not the immutable source identity. CocoIndex-owned derivatives only — never delete PG canonical members." | cocoindex | n |
| 10 | 19 | 2026-10-27 | agent | "Standalone DuckDB 2.0 LTS private Quack server for ELT/candidate assembly; retire pg_duckdb from PostgreSQL only after shadow parity, backup/restore, restricted dependency graph, owner-approved change. Never CASCADE." | duckdb; pg_duckdb retirement needs owner approval | n |
| 11 | 20 | 2026-10-27 | agent | "Dremio Community first-class SQL virtualization/workspace ... Dremio folder does NOT define physical atomic membership." | dremio | n |
| 12 | 21 | 2026-10-27 | agent | "SurrealDB exactly intake and analysis namespaces ... SurrealFS is adopted and serves logical per-unit working filesystem and generated artifacts; it is NOT an automatic B2 mount or excuse to copy all B2 originals." | surreal ns | n |
| 13 | 22 | 2026-10-27 | agent | "Go/Temporal retains durable orchestration; context-first without hash/approval/custody/evidence gates, no automatic evidence promotion, replay-safe Activities; relevant legacy Weaviate/Neo4j stays until feature parity and accepted retirement." | temporal | y: Weaviate/Neo4j (retention now superseded) |
| 14 | 25-29 | 2026-10-27 | agent | Five fixtures: AI conversation (multi-format, branches, "permanent context-only"); Human SMS/MMS (participants, device/account identity); PDF text + scanned page OCR/boxes; Screenshot ("do not infer independent human-message evidence from screenshot"); Geodata Google Timeline ("no arbitrary two-hour windows"). | fixtures | n |
| 15 | 31 | 2026-10-27 | agent | "exact version/native locator -> discovered candidate -> accepted source membership distinct -> Surreal intake projection -> SurrealFS unit -> appropriate SBV/RAGFlow/Timesketch/etc expanded view -> exact original return; failure/retry/idempotency without silent deletions." | acceptance | n |
| 16 | 34 | 2026-10-27 | agent | "No broad production cutover, B2 moves/deletes, graph store retirement, new paid models or automatic deployment authorized by this planning branch. Reports distinguish designed, code-present, tested, deployed and live-accepted states." | reporting | n |

### docs/planning/propria-unified-pivot-20261027/CONTRACT.md (2026-10-27, "proposed, not deployed")
| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-10-27 | agent | "behavioral integration contract, not authorization to introduce another runtime or new global rules. Prefer preserving typed existing Workbench BFF/Temporal endpoint contracts." | scope | n |
| 2 | 5-12 | 2026-10-27 | agent | UnitRef: unit_id, manifest_revision:number, source_version_ref ("exact source generation/version, not a display path"), member_id?, native_locator?{kind, ordinal, page, bbox, span, time}. | UnitRef | n |
| 3 | 14-17 | 2026-10-27 | agent | WorkbenchContext: unit, selectedRecordRef, selectedChunkRef, selectedEventRef, activeCard, filters, scrollAnchor, returnTo. | context | n |
| 4 | 19-23 | 2026-10-27 | agent | ActivityOutcome: workflow_id, run_id, status 'registered'|'running'|'partial'|'failed'|'complete', stages[{id,status,receipt_ref,derived_ref,error}], source_return{provider,key,provider_version_id,native_locator}. | enum | n |
| 5 | 27-33 | 2026-10-27 | agent | Routes: GET /api/units/{unit_id}?revision=; /workspace ("must not claim every card is processed"); /members?cursor=; /related?kind=; /source-return?member_id=&version= ("version-pinned original open via existing source adapter, not SurrealFS computed path"); POST /working-collections ("idempotency key, expected revision and authorized actor; does not change PG accepted membership"); GET /api/workflows/{workflow_id}/status. | routes | n |
| 6 | 36 | 2026-10-27 | agent | "B2 physical originals; PG accepted catalog; CocoIndex owns only derivative/staging tables; standalone DuckDB 2.0 performs ELT; Dremio owns logical VDS; SurrealDB intake+analysis own working graph/vector/memory; SurrealFS owns working file entries; no automatic acceptance, evidence promotion or wholesale B2 copies." | authority | n |
| 7 | 39 | 2026-10-27 | agent | "Status response cannot turn 'selected' into 'published' without sink readback. Error shape follows existing Workbench ApiError (HTTP 409 revision conflict, 410 retired generation, 403 denied, 503 source unavailable)... No new websocket if current polling/streaming works." | errors | n |
| 8 | 41-45 | 2026-10-27 | agent | Gates: Uxx acknowledges identity/return link; DTO adopted independently in mocked tests; "SurrealFS projection passes cold-reopen before user sees file entries as durable"; "Real five-family acceptance, replay and donor parity before release." | gates | n |

### docs/planning/propria-unified-pivot-20261027/HANDOFFS.md (2026-10-27)
| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 1 | 2026-10-27 | owner (per doc) | "Bounded specialist handoffs — owner cap five active build chats" | agent cap | n |
| 2 | 3 | 2026-10-27 | agent | "Creating these plans does not dispatch an agent. Only parent owns merge/deploy" | process | n |
| 3 | 6-9 | 2026-10-27 | agent | PIVOT-01 "every donor row has functionality retention disposition"; PIVOT-02 "add/modify/rename/delete/missing-sidecar synthetic tests preserve originals and accepted membership"; PIVOT-03 "no production extension drop". | work items | n |
| 4 | 12-17 | 2026-10-27 | agent | PIVOT-04 "cold-reopen, restart, source-return, and no mutation to B2/PG authoritative members"; 05 "no evidence promotion"; 06 "do not rebuild mature parsers"; 07 "no yellow"; 08 "every donor feature either test-covered or signed owner exception"; 09 "VPS-only live journey ... no checklist-as-deployment". | work items | n |
| 5 | 20 | 2026-10-27 | agent | "Accepted unit is unit_id + manifest_revision + source_version_ref + native locator; no path/title/hash similarity used as authoritative identity. Context processing does not constitute evidence promotion." | identity | n |

### docs/planning/propria-unified-pivot-20261027/PHASE-0.md (2026-10-27)
| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-10-27 | agent | "Must be completed before any migration code, database DDL, or new agent-chat launch. No production writes." | gate | n |
| 2 | 9 | 2026-10-27 | agent | "workbench/web/AGENTS.md forbids headless Chrome, Edge or Playwright on owner's Windows desktop; VPS/CI only." | env rule | n |
| 3 | 22 | 2026-10-27 | agent | Backend B0 hard exit: exact heads/worktrees; active chats (<=5); owners of writer/schema/UI lanes; service versions redacted; backup/restore locations; baseline scoped tests with actual commands. "If any absent, mark B0 blocked and don't pretend validated." | acceptance | n |
| 4 | 25 | 2026-10-27 | agent | Frontend F0: "lint, build, browser-free smoke against exact checked commit succeed or fail with receipts. No Windows browser." | acceptance | n |
| 5 | 28 | 2026-10-27 | agent | Vertical slice: "Verify simulated file removal does not remove accepted member; replay doesn't duplicate; context doesn't auto-promote evidence." | acceptance | n |
| 6 | 31 | 2026-10-27 | agent | Stop line: "Do not remove pg_duckdb, create a second canonical catalog, copy original B2 contents to SurrealFS, enable new paid AI providers, send case payloads in public issues, destroy old Neo4j/Weaviate, merge/deploy production or initiate >5 agent chats" | stop line | y: Neo4j/Weaviate |

### docs/planning/propria-unified-pivot-20261027/P0-OBSERVATIONS.md (2026-10-27)
| 1 | 13 | 2026-10-27 | agent | "duckdb ... v1.5.5 ... NOT the target standalone DuckDB 2.0.0 server. ... must not be upgraded in-place blindly." | duckdb | n |
| 2 | 22 | 2026-10-27 | agent | "Do not claim current server/container/version or readiness; retry only through authorized existing admin tooling." | verification | n |
(rest = observed versions/status)

