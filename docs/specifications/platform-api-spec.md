# Platform API spec: the contract the front end builds against

> _Byline: Claude Code · Opus 5.5 · 2026-12-02. Design only: no code, deploy or data change. Stele TASK-299 (P0)._

Machine-readable twin: [`platform-api.openapi.yaml`](platform-api.openapi.yaml) (OpenAPI 3.1). Codex generates the typed client and mock server from it. Where it and this page differ, the YAML wins. Once a route is served, the live `GET /openapi.json` on the platform API wins over both.

Matt, 2026-12-02:
- 15:29: "WE NEED AN AGENT TO DESIGN THE SPEC ACROSS THE APP"
- 15:30: "I JUST WANT SOMETHING THE FRONT END CAN WORK FROM WHILE THE BACK IS FIXED"
- 15:31: "USING THE NEWER DESIGN SPEC NOT CURRENT BS"

Standing rulings:
- "it all needs to be a single api callable from work bench or agent or mcp"
- "claude is backend codex front"
- **Back end and front end are separate (Matt, 2026-12-03 15:50 and 15:52).** Matt, 15:50: "keep in mind we have seperated the fronmt from the back e3nd". Matt confirmed this text, as quoted by the assistant: "Back end: DuckDB and SBV each do their jobs behind API routes. Nothing in them draws a screen. Front end: separate. It only calls the routes. 'Display messages later' means the front end showing what the API hands it; the back end's part is a route that returns the messages." His words on it, 15:52: "thsats the pattern across the board from now on".
- "anything that would be a display can be read from this surface; accept is just another api rest command upon my approval"
- every secret and URL is a Coolify variable

## Where the screens come from

The screens come from the new design only. Today's `/api/*` screens and routes are used for one thing: marking an endpoint **live**.

- **The TASK-72 plan** (`docs/planning/task72-ui-plan-20261130.md`), surfaces A to F.
- **The approved concepts** in `docs/design/ui-ux-audit-20261128/`: 01 Sources, 02 Create-Cell flow (Matt chose Concept 02 on Dec 2), 04 and 05 Investigation, 06 Analysis with derived works, and 07 Corpus.
- **Codex's redesign previews**: `surfaces/redesign/{sources,sms,p3-review}-workspace.tsx`, recorded in commits f65fd6d1a and 58a6fe2a2 (Create Cell), c4b3b1dae (Apply) and b58af97ef (holder prompt).
- **Codex's draft client** `web/src/lib/platform-workbench-api.ts`. This spec keeps its type names and shapes wherever they exist, so Codex changes the fewest lines.

Cell buckets, new raw runs and normalized data use `analysis/main`. Slice 1 keeps Cell records in the existing Studio workspace. [Storage decisions](../decisions/2026-12-02-one-analysis-database.md)

## Rules for every endpoint

| Rule | What it means |
|---|---|
| One surface | Every operation is `/v1/...` on `propria-platform-api`. Workbench, agents, CLI and later MCP call the same routes. The browser never talks to Surreal, B2, Holdings or Temporal directly. |
| Kinds | Each operation carries `x-kind` in the YAML. **read**: GET with no side effect. A POST that only computes a preview is also a read and says so. **action**: long-running. It returns `202 {operation_id}`, and you follow it with `GET /v1/activity/{operation_id}`. **decision**: Matt's approval only. It passes `server/decider.py` and is stored with `acted_by` before anything runs. Some decisions are also long-running and then return `202 {operation_id, decision_id}`. |
| Status | Each operation carries `x-status`. **live** means it is served on `/openapi.json` today. **planned** means the shape is fixed and the route is not served yet. |
| Errors | Every error is `{error, detail}`. `error` is one of `bad_request`, `forbidden`, `not_found`, `conflict`, `invalid`, `upstream_failed` or `unavailable`. The HTTP codes are 400, 403, 404, 409, 422, 502 and 503. The UI shows errors loudly. A run that fails after it starts is not an HTTP error: its status is `failed`, with `error`. |
| Lists | A list returns `{items:[...], next_cursor}`. A paged list takes `?cursor=&limit=`. `next_cursor` is null on the last page, and the cursor is an opaque string. |
| Ids | Ids are opaque strings: `cell_id` (`ctr_...`), `package_id` (`pkg_...`), `run_id` (`run_...`), `operation_id` (= the Temporal workflow id), `decision_id`, `candidate_id`, `occurrence_id` and `version_id` (Holdings), `person_id`. Clients never parse ids. |
| Auth | Reads are open on the tailnet. Decisions are listed in `server.decider.IDENTITY_PATHS` and need the Workbench session. The rules are unchanged from `platform-api.md` rule 3: Matt decides, a listed agent may submit for him with `acted_by` recorded, and anyone else gets 403. `GET /v1/me` tells the UI who is calling. |
| Naming | Paths are plural nouns in kebab-case. Fields are snake_case. Times are ISO 8601 UTC strings. One exception carries over: the SMS raw fields stay exactly as SBV gives them, which includes unix seconds. |
| Versioning | The `/v1` prefix stays. A breaking change gets a new path, never a silent shape change. |
| MCP | Deferred (Matt 12:16). Every operation has an `operationId`, a tag, a summary and typed bodies, so MCP tools can be generated from this file later. |
| Config | Hosts, buckets and keys are Coolify shared variables (`SOURCE_BUCKET`, `SURREAL_ANALYSIS_URL`, `TEMPORAL_ADDRESS`, `B2_*` and so on). No value is written into the API. |

## Screens and the endpoints each one needs

Legend:
- **Kind:** R = read, A = long-running action, D = decision. "D+A" means a decision that also runs long.
- **St:** L = live, P = planned.

Full request and response JSON for every endpoint, with examples, is in the YAML.

### 1. Sources: browse and pick (TASK-72 A, Concept 01)

| Method | Path | Kind | St | Request → response |
|---|---|---|---|---|
| GET | `/v1/sources/roots` | R | P | → `{items:[{root_id, provider, label}]}` |
| GET | `/v1/sources/tree` | R | P | `?root_id=&path=&cursor=` → `{items:[SourceEntry], next_cursor}`. Children are loaded one folder at a time. |
| GET | `/v1/sources/search` | R | P | `?q=&type=&location=&cursor=` → `{items:[SourceEntry], next_cursor, index_generation, stale}` |
| GET | `/v1/sources/occurrences/{occurrence_id}` | R | L | → `SourceEntry` plus `versions[]` and `copies[]` |
| GET | `/v1/sources/occurrences/{occurrence_id}/content` | R | P | `?version_id=` plus a `Range` header → the bytes, for inline preview |
| GET | `/v1/sources/bad-names` | R | P | `?q=&cursor=` → `{items:[{name_id, file_name, location}]}`. This is the separate name list and is never searchable as content. |
| GET | `/v1/sources/bad-names/{name_id}/intact` | R | P | → `SourceEntry` (the intact twin), or 404 |

- `SourceEntry` is `{occurrence_id, version_id, source_id, location, path, name, type, size, is_folder, device?}`. It matches Codex's `SourceFile`.
- These are reads over Holdings (search, browse, read, resolve).
- **Replaces** `/api/intake/discovery/{search,copies,holdings/*}`, `/api/studio/api/{scan-roots,tree}` and `/api/proffer/source-inspection`. The interim live reads are `GET /v1/search` and `/v1/search/copies`.

### 2. Sources: candidate contents and boundary (TASK-72 B)

| Method | Path | Kind | St | Request → response |
|---|---|---|---|---|
| GET | `/v1/candidates` | R | L* | `?kind=package\|container&cursor=` → `{items:[Candidate]}` |
| GET | `/v1/candidates/{candidate_id}` | R | L* | → `Candidate` with `members[]` and `missing[]` |
| POST | `/v1/packages/preview` | R (no state) | P | `{boundary:{root_id, path}?, members:[MemberPin]}` → `{members:[{...MemberPin, path, state: added\|excluded\|missing\|required}], destination_preview}` |

- `L*` means the data is live today at `/v1/studio/candidates/candidate_{packages,containers}[/{id}]`. The new path is planned. Codex can call the live path behind the client seam until then.
- `MemberPin` is `{source_id, occurrence_id, version_id}`.

### 3. Create Cell and Apply (TASK-72 C, Concept 02)

| Method | Path | Kind | St | Request → response |
|---|---|---|---|---|
| GET | `/v1/cells` | R | L | → `{items:[Cell]}` |
| GET | `/v1/cells/{cell_id}` | R | L | → `Cell` with `packages[]` and `index_revision` |
| POST | `/v1/cells` | D | L | `{name, description?, request_key}` → 201 `{cell_id, name, description, home_folder, b2_prefix, bucket, approved_by, created_at}` |
| POST | `/v1/cells/{cell_id}/packages/placement-preview` | R | L | Same Package selections and request keys as Apply, plus the Cell revision. Returns the exact Package folder, files, .PACK folder and a digest for each Package. |
| POST | `/v1/cells/{cell_id}/packages` | D+A | L | `{name, description?, package_format?, request_key, expected_membership_revision, placement_digest?, members:[{occurrence_id, shown_version_id}]}` → 202 `{operation_id, package_id, decision_id}` |
| GET | `/v1/cells/{cell_id}/index` | R | L | → `{cell_id, index_revision, packages:[{package_id, members:[{...MemberPin, relative_path}]}]}` (the committed index) |
| GET | `/v1/packages/{package_id}` | R | L | → `Package`: `{package_id, cell_id, name, description, members[], receipt?, metadata_paths[], placement_status, metadata_status}`. The receipt comes from Studio's committed placement for the current members and the live Cell bucket files. A membership recorded through Studio's exact-path selection can lack a catalog `source_id`. |
| PATCH | `/v1/cells/{cell_id}` | D | P | `{description}` → `Cell`. Sets or changes the Cell description; `null` clears it. |
| PATCH | `/v1/packages/{package_id}` | D | P | `{description}` → `Package`. Sets or changes the Package description; `null` clears it. |
| DELETE | `/v1/cells/{cell_id}` | D | P | Removes the Cell records, keeps referenced objects and hides leftover B2 files with delete markers. Returns the Cell ID and the kept and hidden files. |

Workbench reviews a selection through Studio's `POST /api/studio/api/selections/prepare-apply`. Send a `request_key` with either `items:[{root_id,path}]` or a saved `candidate_id` and its `proposal_revision`. The owner-authorized preparation freezes the complete whole-file membership and returns each saved `occurrence_id` and `shown_version_id` with its path and size. Preparation saves source observation metadata before Apply. The same preparation key returns the same selection. Workbench uses the saved pins to calculate exact destination keys before Apply. It submits the same request key, saved pins and placement digest. If the planned paths or pins change, Apply requests a fresh review before changing membership. `package_format`, when supplied, is validated by the Studio format registry.

Matt's rulings on these routes (2026-12-02, 15:41 to 15:43):
- **Folder** ("ITS NECVER BEEN THE ID   VERY SPECIFDICALKLY NPT THE FUCKING ID"). A Cell's B2 folder is never the cell id. It is the stored `home_folder`, `<Label>__<ctr_id[:12]>` (for example `sms__ctr_<id12>` for Matt's `sms` cell, `katrina_data__ctr_<id12>` for Katrina's). The route reads it from the cell head through `where_it_is()` and never recomputes it. `b2_prefix` is `vault/propria-containers/<home_folder>`, and the bucket backend is `global://vault/propria-containers/<home_folder>`.
- **Descriptions** (Matt 16:22, "AND PACKAGE FOR THAT MATTER AT LEAST BUILD THE FIELD AND API AND WE WILL DESIGN HOW TO FILL IT Later"). Cells and Packages both carry an optional `description`: on Create Cell, per package on Apply, on every Cell and Package read, and settable later through the two PATCH routes. **How descriptions get filled is to be designed later.**
- **Names.** Matt's cell is `sms`, with packages `sms_<YYYYMMDD>`. Katrina's cell is `katrina_data`, with packages `katrina_sms_<YYYYMMDD>`.
- **Create** ("ADD DESCRIPTION"). `description` is stored as a new field on the cell head. `name` becomes the cell `label`: only `A-Za-z0-9_-` is allowed (422 otherwise), and it must be unique ignoring case (409 if taken). `approved_by` comes from the authenticated owner, never from the body. Retrying with the same `request_key` returns the same Cell.
- **Apply members** ("I GUESS THE PLAN"). The body names saved occurrence ids, not client version pins. For each member the route reads the stored `source_version_id` and checks it equals `shown_version_id`, the version the screen showed. On any mismatch it refuses with 409.
- **Apply run** ("THE SEEM OK"). Apply also takes `request_key` and `expected_membership_revision`; if the Cell's membership revision has moved on, it refuses with 409. One Apply runs adopt, then place. If placement fails, the adoption is kept, and a retry with the same `request_key` resumes placement idempotently instead of adopting twice. Routes say "cell"; ids stay `ctr_...`.
- **Completion:** when `GET /v1/activity/{operation_id}` reports `completed`, its `result` holds the `PackageReceipt`: `{package_id, cell_id, pack_path, membership_revision, plan_digest, receipt_id, members:[{source_id, version_id, b2_key, bucket_file}], placed_at}`. `bucket_file` is the member's pointer in the Cell bucket, `type::file(<cell_id>, "/<package folder>/<path>")`.
- **Replaces** `/api/studio/api/{packages,proposals,proposals/{id}/run}` and `/api/proffer/placement*`.
- **Storage:** `cs_container` and `cs_package`, plus the Cell bucket (`DEFINE BUCKET`).

### 4. Corpus: read what was adopted (TASK-72 D, Concept 07)

| Method | Path | Kind | St | Request → response |
|---|---|---|---|---|
| GET | `/v1/packages/{package_id}/tree` | R | P | `?path=&cursor=` → `{items:[{path, name, is_folder, size, mime_type}]}` |
| GET | `/v1/files/{cell_id}/content` | R | P | `?path=` plus `Range` → the bytes, streamed from the Cell bucket |
| POST | `/v1/packages/{package_id}/process` | D+A | P | `{}` → 202 `{operation_id, decision_id}`. This is the explicit Process, never automatic. |
| GET | `/v1/ai-chats/{package_id}/conversations` | R | L | `?cursor=&limit=` → `{source, items:[Conversation], next_cursor}`. Source includes the placed export's occurrence and version. |
| GET | `/v1/ai-chats/{package_id}/conversations/{conversation_id}/turns` | R | L | `?cursor=&limit=` → `{source, conversation, items:[{turn, role, text, at, native_id}], next_cursor}`. Turns count from 0, and native ids are kept. |

- **Replaces** `/api/studio/api/packages/{id}/tree|preview`, `/api/proffer/decoded/*` and `/api/context-reader/*`.
- **Interim live read:** `/v1/studio/documents/packages/{id}/turns`.

### 5. SMS workspace (Codex `sms-workspace.tsx`)

The default Messages view reads one normalized timeline from
`GET /v1/sms/tables/message/window`. It orders by instant and record ID,
oldest first, across platforms and lines. Pass the previous page's
`next_cursor` as `cursor` to continue. Beside each message time, show the
platform and available line, device or counterpart. Source details retain
the original file, position and RAW reference where recorded. RAW views
stay separate. For a bounded window supply both `from` and `to` with
offsets and use `next_offset` instead of a cursor.

**Consolidation and duplicate disposition (owner decision, December 15).**
The managed Cell becomes the working copy. A placement receipt must distinguish
verified destination bytes from confirmed removal of the old active source.
Log intent before moving files and read back both locations afterward under
the repository move logging rule. Retain receipts outside the affected Package.
For a fully parsed backup with every thread decided and all records and parts
verified redundant, move the original to a recoverable duplicate folder outside
the managed Cell for one to two days. Verify it there before removing the
duplicate Package and its contents from the Cell. Zero new Keep rows alone
cannot establish redundancy. No permanent purge is authorized by this rule.

For iMessage HTML without offsets, preserve the printed clock and source
position in RAW. Leave the instant unresolved until the source zone is
confirmed. Only resolved instants are eligible for the normalized timeline.
For an existing completed iMessage import, submit Process again with the same
Package, version, SHA-256, thread and record count and set `zone` to `UTC`.
The worker records the owner and time of confirmation, resolves the stored
wall clocks and normalizes eligible messages from RAW. The receipt reports
the original import totals and the current normalized count. Repeating that
confirmation checks for missing eligible messages and returns the receipt.
A confirmed zone cannot be changed this way.
This decision applies per export and leaves identifier validity dates intact.
An owner can separately confirm a dated phone attribution across all dates
with `PUT /v1/sms/runs/{run_id}/phone-confirmations` and `all_dates: true`.
Retain the earlier statement and reject conflicts with a different person.

| Method | Path | Kind | St | Request → response |
|---|---|---|---|---|
| POST | `/v1/sms/packages/{package_id}/process` | A | L | Owner-reviewed direct iMessage ZIP or Google Voice HTML. Verify the Studio placement, saved Keep, version, SHA-256 and expected count. Preserve native records and publish eligible dated messages. Return the RAW and normalized counts. |
| GET | `/v1/sms/sources` | R | L | → `{items:[SmsSource]}` from committed Studio Package placements on configured stores. |
| POST | `/v1/sms/sources/{source_id}/process` | A | L | Optional `{own_lines: string[]}` describes the device that produced this backup. Returns the thread-index path, thread count and exact source version. For Matt, returns `pending_review` and starts the saved-decision export if zero. Follow `export.run_id` for the receipt and cache flush. |
| GET | `/v1/sms/sources/{source_id}/threads` | R | L | → `{items:[SmsThread]}` |
| PUT | `/v1/sms/thread-decisions` | A | L | Load the owner's reviewed `{keep:[{thread_key}], always_remove:[{thread_key}]}` from the saved list. Returns the counts persisted. Repeating the same list is safe. |
| POST | `/v1/sms/runs` | A | L | `{source_id, cell_id, thread_keys[]}` or `{source_id, cell_id, use_kept_threads:true}` → 202 `{run_id, status:"running", counts, tables[]}`. Saved Keep mode is scoped to Matt's SMS Cell. The copy workflow matches saved keys against SQLite before writing raw rows and flushes the cache after the raw copy succeeds. The Cell bucket receives the selected attachments. `run_id` is also the `operation_id`. |
| GET | `/v1/sms/runs` | R | L | `?source_id=` → `{items:[SmsRun]}` |
| GET | `/v1/sms/runs/{run_id}` | R | L | → `SmsRun` |
| GET | `/v1/sms/runs/{run_id}/messages` | R | L | `?cursor=&limit=` → `{items:[{idx, ...SBV fields}], next_cursor}` |
| GET | `/v1/sms/runs/{run_id}/attachments` | R | L | → `{items:[SmsAttachment]}` |
| GET | `/v1/sms/runs/{run_id}/attachments/{index}/content` | R | L | → the file stream |
| PUT | `/v1/sms/runs/{run_id}/holder` | D | P | `{backup_holder, device_owner?}` → `SmsRun` with `backup_holder` set |

- The full contract is `modules/Probata/probata/docs/contracts/sms-raw-copy.md`.
- Process saves the device-line list and exact input version alongside the Package thread index. A known failed Linode lint triggers streamed recovery, preserves the original as `.xml.bak`, and publishes the strictly linted repair at the original Package path. Process uses that repaired version. Run uses that index and its Cell for the selected threads. Unknown device lines can be left empty.
- SMS imports share the `analysis/main` raw table and keep separate run records. The holder is a separate planned write joined by run ID.

### 6. Normalization: people, identifiers, threads, messages

| Method | Path | Kind | St | Request → response |
|---|---|---|---|---|
| POST | `/v1/sms/runs/{run_id}/normalize` | A | P | `{}` → 202 `{operation_id}`. It maps raw rows to `person`, `identifier`, `thread` and `message` in `analysis/main`. |
| GET | `/v1/people` | R | P | `?q=&cursor=` → `{items:[{person_id, display_name, identifiers_count}]}` |
| GET | `/v1/people/{person_id}` | R | P | → `{person_id, display_name, identifiers:[{identifier_id, kind, value, aliases[]}], threads[]}` |
| POST | `/v1/people/{person_id}/identifiers` | D | P | `{identifier_id}` → `{decision_id, acted_by, decided_at}`. It attaches an identifier and so is an identity decision. |
| GET | `/v1/threads` | R | P | `?person_id=&run_id=&cursor=` → `{items:[{thread_id, participants[], first_at, last_at, messages}]}` |
| GET | `/v1/threads/{thread_id}/messages` | R | P | `?cursor=` → `{items:[{message_id, sent_at, sender_person_id?, sender_identifier, text, attachments[], raw:{run_id, raw_index}}]}` |

- **Replaces** `/api/case-identity/*` (that screen is removed), and the SMS part of `/api/imported/*`.

### 7. Activity, extraction and review (TASK-72 E, Codex `p3-review-workspace.tsx`)

| Method | Path | Kind | St | Request → response |
|---|---|---|---|---|
| GET | `/v1/activity` | R | L | `?status=running\|failed\|open_or_failed&workflow_type=&limit=` → `{items:[Operation], truncated}` |
| GET | `/v1/activity/{operation_id}` | R | L | → `Operation` plus `pending_activities[]`. A completed Package Apply includes the verified placement receipt in `result`. |
| POST | `/v1/activity/{operation_id}/cancel` | D | P | `{reason}` → `Operation` |
| POST | `/v1/extraction/runs` | A | P | `{sms_run_id, thread_key}` or `{package_id}` → 202 `{extraction_run_id, operation_id}` |
| GET | `/v1/extraction/runs/{extraction_run_id}` | R | P | → `{extraction_run_id, status, stages:[{name, status, counts, cost_usd, seconds, error?}], error?}` |
| GET | `/v1/review/queue` | R | P | `?cursor=` → `{items:[{kind, id, title, waiting_since, link}]}`. This is everything waiting on Matt. |
| GET | `/v1/review/candidates` | R | P | `?extraction_run_id=&status=&type=&cursor=` → `{items:[ReviewCandidateSummary], next_cursor}` |
| GET | `/v1/review/candidates/{candidate_id}` | R | P | → `ReviewCandidate`: summary, `payload` and `source{exact_text, run_id, row_indexes[], conversation[]}` |
| POST | `/v1/review/candidates/{candidate_id}/decision` | D | P | `{action: accept\|reject\|edit\|defer, edited?, note?}` → `Decision` |
| GET | `/v1/review/decisions/{decision_id}` | R | L | → `Decision`, so a choice survives a closed tab |
| GET | `/v1/review/pending` | R | L | Existing AI-chat package runs (P1, P2 and the old P3) |
| GET | `/v1/review/runs/{workflow_id}/chunk-plan` and `.../chunk-plan/text` and `.../held-batch` | R | L | The existing P2 and P3 reads |
| POST | `/v1/review/runs/{workflow_id}/{metadata,chunk,candidate,commit}-decision` | D | L | The existing P1, P2 and P3 decisions. Bodies are as served. |

- `{operation_id}` in `/v1/activity/{operation_id}` is the same path parameter the live route calls `{workflow_id}`. The URL is identical.
- `defer` is Matt's "Not now".
- "Modify to keep" is `edit`, which stores a separate reviewed revision and keeps the original.
- **Replaces** `/api/review/*` (now a hidden alias), `/api/ai-candidates/decision`, `/api/context/.../candidates/decision`, `/api/proffer/previews/{h}/decision` and `/api/runs/*`.
- **Storage:** the held-candidate store, which still waits on Matt's DDL approval.

### 8. Investigation, cockpit and Analysis (TASK-72 F, Concepts 04, 05 and 06)

| Method | Path | Kind | St | Request → response |
|---|---|---|---|---|
| GET | `/v1/analysis/objects` | R | P | `?type=&person_id=&event_id=&q=&cursor=` → `{items:[AnalysisObject]}`. Covers the seven typed objects, events and accounts. |
| GET | `/v1/analysis/objects/{object_id}` | R | P | → `AnalysisObject` with `sources:[SourceSpan]`, `revisions[]` and `review` |
| GET | `/v1/analysis/objects/{object_id}/neighbors` | R | P | `?relation=&cursor=` → `{items:[{relation, object: AnalysisObject, basis}]}`. Competing accounts, supports and challenges. |
| GET | `/v1/timeline` | R | P | `?from=&to=&person_id=&time_basis=occurred\|stated\|known&cursor=` → `{items:[{object_id, type, title, time:{basis, start?, end?, uncertain}, sources:[SourceSpan]}], undated_count}` |

- `SourceSpan` is `{source_id, version_id, run_id?, row_index?, start, end, exact_text}`.
- **Replaces** `/api/timeline*`, `/api/analysis/*` and `/api/entities`.

### 9. Work products: the six artifacts and eight outputs (Concept 06, "Living work products")

| Method | Path | Kind | St | Request → response |
|---|---|---|---|---|
| GET | `/v1/artifacts` | R | P | `?kind=conversation_analysis_packet\|event_reconciliation_record\|evidence_assessment_card\|issue_analysis_card\|investigation_gap_ticket\|change_impact_record&status=&cursor=` → `{items:[ArtifactSummary]}` |
| GET | `/v1/artifacts/{artifact_id}` | R | P | `?revision=` → `Artifact` (its body and pinned input revisions) |
| POST | `/v1/artifacts/{artifact_id}/revisions` | D | P | `{base_revision, body, note?}` → `Artifact` (the new revision). An edit never overwrites. |
| GET | `/v1/work-products` | R | P | → `{items:[{wp_id: WP01..WP08, title, updated_at, open_items}]}` |
| GET | `/v1/work-products/{wp_id}` | R | P | `?as_of=&cursor=` → `{wp_id, title, as_of, sections:[{heading, rows:[{object_id, text, sources:[SourceSpan]}]}]}`. A view over reviewed records. |
| POST | `/v1/exports` | A | P | `{wp_id?, artifact_ids?, format: pdf\|docx\|json, as_of?, redact?:false}` → 202 `{export_id, operation_id}`. Freezes the exact input revisions. |
| GET | `/v1/exports/{export_id}` | R | P | → `{export_id, status, format, pinned_revisions[], created_at}` |
| GET | `/v1/exports/{export_id}/content` | R | P | → the file. This is Print: the browser prints the PDF. |
| POST | `/v1/exports/{export_id}/email` | D | P | `{to[], subject, body?}` → `Decision`. See open question 1. |
| POST | `/v1/exports/{export_id}/advocatio` | D+A | P | `{matter_id, court_case_id?}` → 202 `{operation_id, decision_id}`. It sends a `LegalSourcePackage` to Advocatio `POST /v1/legal-source-packages:import`, and the result carries `accepted_item_count` and `omitted_item_ids`. |

- **Replaces** `/api/intermediate/*`, `/v1/intermediate/context-products` and `/api/derived-publication`.

### 10. Admin and identity

| Method | Path | Kind | St | Request → response |
|---|---|---|---|---|
| GET | `/v1/me` | R | P | → `{principal, is_owner, may_decide}` |
| GET | `/health` | R | L | → `{status}` |
| GET | `/v1/health/deps` | R | L | → the state of each dependency |

## Build order

| # | Slice | State |
|---|---|---|
| 0 | `/v1/activity`, `/v1/sms/*` reads and copy, the existing `/v1/review/*` | **Live.** Codex wires these now. |
| 1 | `GET/POST /v1/cells`, `POST /v1/cells/{id}/packages`, `GET /v1/packages/{id}`, `result` on `/v1/activity/{id}`, `GET /v1/me` | **Codex is waiting on this now** (TASK-20 / TASK-72 Concept 02). It is gated on Matt approving the Surreal storage design. |
| 2 | `PUT /v1/sms/runs/{id}/holder`, `POST /v1/activity/{id}/cancel` | Codex is waiting (TASK-21 comment 0937970c). Small. |
| 3 | `/v1/extraction/runs`, `/v1/review/queue`, `/v1/review/candidates*` | Codex is waiting (TASK-22). It needs the extractor choice and the held-candidate DDL approved. |
| 4 | `/v1/sources/*`, `/v1/candidates*`, `/v1/packages/preview`, `/v1/packages/{id}/tree`, `/v1/files/{cell_id}/content` | After 1. It wraps Holdings and Studio reads that exist today. |
| 5 | `/v1/sms/runs/{id}/normalize`, `/v1/people*`, `/v1/threads*` | After 2. It uses the normalized-layer mapping functions in the Surreal design. |
| 6 | `/v1/packages/{id}/process`, `/v1/ai-chats/*` | After 4 |
| 7 | `/v1/analysis/*`, `/v1/timeline` | After 3 and 5 |
| 8 | `/v1/artifacts*`, `/v1/work-products*`, `/v1/exports*` | After 7 |
| 9 | Delete the `/api/*` routes each slice replaced, and generate MCP from this file | MCP is deferred by Matt. |

Each slice is done when its routes are served on `/openapi.json`, `x-status` flips to live, and a real record round-trips through the Workbench.

## Open questions for Matt

1. **Email and Advocatio.** No ruling was found. Should Propria send email itself, and from which account? Or should it only produce the file for you to send? Is Advocatio's `legal-source-packages:import` the hand-off you want?
2. **Agents deciding.** May an agent listed in `REVIEW_AGENT_PRINCIPALS` submit Create Cell, Apply, Process, exports or Advocatio transfers for you, or only review decisions?
3. **Normalize.** Does normalization run automatically after a raw copy, or on your click?
4. **AI chats.** Does the new `/v1/review/candidates` flow replace the AI-chat P1/P2/P3 run routes, or do both stay?

### Items in this spec that Matt did not say (veto any)

- **`defer` as a fourth review action.** It maps to your "Not now".
- **New route names.** These names are mine: `/v1/sources/*`, `/v1/candidates`, `/v1/packages/preview`, `/v1/files/{cell_id}/content`, `/v1/people`, `/v1/threads`, `/v1/analysis/objects`, `/v1/artifacts`, `/v1/work-products`, `/v1/exports`, `/v1/me`.
- **`POST /v1/extraction/runs` also accepts `{package_id}`.** This lets AI chats go through the same route.
- **Apply member field names** `shown_version_id` and receipt `bucket_file`, and 422 for a label with other characters.
- **The request schema name `DescriptionPatch`, and `null` clearing a description.**
- **A `result` field on `/v1/activity/{id}`.** It carries a finished operation's receipt.
- **Kind assignments.** Attaching an identifier is a decision. Process is a decision and an action. Export is an action. Email and the Advocatio transfer are decisions.
- **`redact` on exports.** It defaults to false. Stored data is never redacted, following the bake-off brief.
- **Opaque cursors and ISO time strings.** They apply to new routes only. The SMS raw fields stay as SBV gives them.
