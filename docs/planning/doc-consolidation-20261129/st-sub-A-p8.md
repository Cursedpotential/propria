### PHASES.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "These are future implementation phases. None is marked runtime-complete by creating this kit." | status | n |
| 2 | 7-15 | 2026-11-04 | agent | Phase exit criteria. P0 "Worker reads one selected source version and independently reads a committed Unity-registered table batch using the actual VPS/B2 configuration"; B1 "every observed occurrence is classified or explicitly unresolved, with complete coverage reported honestly"; F0 typecheck/display all documented processing/error states "without inventing successful results"; B2 "native-to-normalized loss accounting, branches/parts, exact source pointers, and missing attachments preserved; replay does not duplicate logical records"; B3 "Surreal reads back ... resumes an interrupted projection, and returns an exact resolvable original reference"; F1 "find the export, open a message in its full conversation and branch, inspect attachment gaps, and open its exact original"; B4 whole-container plan copy/verify/publish/readback; F2 UI previews the same guarded plan that executes; B5 "Unity is the selected source authority, old si IDs resolve, and rollback does not lose source or annotation data" | acceptance, phases | y: Unity (P0, B1, B5 premise) |
| 3 | 17 | 2026-11-04 | agent | "P0-B3/F1 is the first useful vertical slice. B4/F2 adds physical organization. B5 widens the catalog cutover." | sequencing | n |

### PHASES.backend.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5 | 2026-11-04 | agent | "Reuse existing VPS services through Coolify. Run existing focused checks before changing integration code. No new production service or catalog write is implied by reading this kit." | scope | n |
| 2 | 13 | 2026-11-04 | agent | B1 scope: "proposed catalog_unity.py adjacent to catalog.py ... Preserve InventoryRow and DiscoveryReport behavior. Do not mint a new scanner framework." | catalog-adapter | y: Unity |
| 3 | 21 | 2026-11-04 | agent | B2: "Native attachment matching and streaming are execution work in this phase, not future schema notes." | normalization | n |
| 4 | 29 | 2026-11-04 | agent | B3: "Match the deployed Surreal SDK before writing. Embeddings remain optional." | surreal | n |
| 5 | 37 | 2026-11-04 | agent | B4: "Preserve compressed/uncompressed/.propria layout. Normalize and place independently; place only from the selected revision and explicit scope." | placement | n |
| 6 | 45 | 2026-11-04 | agent | B5: "Do not backfill historical rows as freshly processed context. No dual independent source-catalog writers after cutover." | cutover | y: si/Unity |

### PHASES.frontend.md (2026-11-04, Nov 5 header)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | agent | "Current visual and interaction authority is Propria Workspace Design System, approved in APPROVAL.md. ... "Existing UI" below names integration entry points and services, not permission to preserve the retired shell or rejected layouts." | design, supersession | n |
| 2 | 7 | 2026-11-04 | agent | "Proposed catalog-ingest-client.ts belongs beside studio-client.ts, not in a new app. ... Do not mount synthetic fallback data in the real UI." | frontend | n |
| 3 | 15 | 2026-11-04 | agent | "Display source versus normalized versus projected status separately. Retain branch navigation, missing-attachment explanation and exact source opening." | frontend, states | n |
| 4 | 23 | 2026-11-04 | agent | "Bind plan and membership revision into the command; show actionable collisions and stale-plan errors. Do not make the owner choose parsers or manually classify every message." | frontend, placement | n |
| 5 | 29 | 2026-11-04 | agent | "A screenshot or successful typecheck is not the end-to-end result." | acceptance | n |

### PROMPTS.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "Sending this file is not permission to deploy, ingest a corpus, or move original files." | scope | n |
| 2 | 15-19 | 2026-11-04 | agent (restating owner decisions) | "The owner chose Unity as source catalog authority replacing si, durable normalized tables queried/transformed with DuckDB, and Surreal as their downstream message/graph consumer. ... AI chats remain searchable context, never evidence." | decisions | y: Unity/si |
| 3 | 21-26 | 2026-11-04 | agent | "The previous work over-focused on schema and did not complete execution. ... Show the first real message journey before expanding providers or designing the full knowledge/memory architecture." | process | n |
| 4 | 36-38 | 2026-11-04 | agent | "A table definition, test suite, endpoint health check or finished deployment is not a completed export journey. ... Deploy only from main through Coolify on the VPS when authorized. Never delete originals or erase other sessions' work." | acceptance, deploy | n |
| 5 | 41 | 2026-11-04 | agent | "all new entry points must carry the repository-required docstrings/comments." | code-standard | n |

### PROMPTS.backend.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3-20 | 2026-11-04 | agent | P0 prompt: "Do not silently add a new service."; baseline commands pytest ContainerStudio tests/test_ai_chat_detector.py tests/test_detector_audit_fixes.py and `go test ./placement` from modules/engine; "Do not invent an RPC URL." | prompt, commands | y: Unity probe |
| 2 | 22-35 | 2026-11-04 | agent | B1: own catalog_unity.py (new) + test_catalog_unity.py; "adding an unused adapter does not complete this." | prompt | y: Unity |
| 3 | 37-52 | 2026-11-04 | agent | B2: parser changes in server/tools/parsers/ai_chat and _chatminer_adapter.py, new server/intake/catalog_ingest/{normalization,publication}.py, Go modules/engine/catalogingest | prompt | partly Unity |
| 4 | 54-67 | 2026-11-04 | agent | B3: projection.py, server/studio/catalog_ingest.py; "Do not merge the old LangChain runtime or require embeddings." | prompt | n |
| 5 | 69-83 | 2026-11-04 | agent | B4: "Use the actual approved casevault/containers layout. ... No permanent deletion or automatic old-source cleanup is authorized by this kit." | prompt, placement | n |
| 6 | 85-98 | 2026-11-04 | agent | B5: "First inventory all si readers/writers ... Do not claim an unreviewed broad consumer search is an executable cutover plan." | prompt, cutover | y: si/Unity |

### PROMPTS.frontend.md (2026-11-04, Nov 5 header)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | agent | "Preserve the existing same-origin API, source identity and router contracts while implementing the approved visual and interaction design. The old instruction to preserve the current Workbench shell is superseded; the current legacy interface and rejected prototype are not design references." | design, supersession | n |
| 2 | 10-20 | 2026-11-04 | agent | F0: "No fake successful response, local-storage source authority, new standalone app, or parser-selection form." | frontend | n |
| 3 | 24-35 | 2026-11-04 | agent | F1: "Missing media must not hide available text. Preserve searchable context labels, never evidence labels." | frontend, ai-chats | n |
| 4 | 39-47 | 2026-11-04 | agent | F2: "Show stale-source errors and collisions without hiding them or retrying against different source bytes. ... No automatic source deletion." | frontend, placement | n |

