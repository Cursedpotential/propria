# HANDOFF: cells as Surreal buckets, front-end API contract, SMS fixes (2026-12-02, afternoon)

Session: 8923beba-efd1-44aa-b137-7e9dd0d008cc
Task: Stele TASK-299 (P0), which also takes the Create Cell and Apply routes from TASK-20. Matt's words: "I JUST WANT SOMETHING THE FRONT END CAN WORK FROM WHILE THE BACK IS FIXED" / "SO A CELL SHOULD BE A BUCKET HUH??" / "AS LONG AS ITS B2 BACKED AND NOT ALL LOCAL DISK".

This continues `docs/handoffs/HANDOFF-2026-12-02-single-api-and-sms-raw.md`, written earlier today. Read that one first.

## Where it stands

### Done and verified

- **Commit `4175f659b`: SBV group thread key fix.** The key is now readable: sorted numbers joined with ",". It also:
  - removes the scan code
  - repairs the main build, which commit `54465edb3` had broken by deleting `surreal_scan.go`
  - fixes the parseonly test fake
  - updates the intakeview test

  Devbox results: engine build passes, and `go test -tags fts5 ./...` passes across SBV.
- **Commit `22fd4e413`:** `deploy/devbox.yaml` passes the B2 variables into the devbox.
- **Session gate hook (`~/.claude/hooks/session_gate.py`):**
  - A message is a stop only if it starts with stop, no, wait, hold or don't.
  - "yes" and "go" count anywhere in a message.
  - Agent and system messages are ignored.
  - Tested against today's real messages.
- **docs-keeper agent:** may now stage only document files, by explicit path.
- **Shared variables created:**
  - B2: `B2_*`, master and scoped
  - Surreal: `SURREAL_ANALYSIS_USER`, `SURREAL_ANALYSIS_PASSWORD`, `SURREAL_ANALYSIS_ROOT_PASSWORD`
  - SMS raw copy: `SMSRAW_COPY_SECONDS`, `SMSRAW_SOURCE_PREFIX`, `SMSRAW_OWN_LINES`
  - `SMSRAW_LINK_SECONDS` was created and then deleted.
- **Codex has the planned Cell routes,** in the Stele TASK-20 reply `8f8c7667`:
  - `POST /v1/cells`
  - `GET /v1/cells` and `GET /v1/cells/{id}`
  - `POST /v1/cells/{id}/packages` (Apply)
  - `GET /v1/activity/{op}`

### Not done or not verified

- **Surreal storage design:** being written by a design agent, at `docs/planning/surreal-storage-design-20261202.md` (uncommitted until Matt approves). It covers:
  - cells as buckets on a global B2 bucket (`global://vault/propria-containers/<cell_id>`)
  - permissions
  - the `/bucket` HTTP route
  - SCHEMAFULL raw tables rolled out with SurrealKit
  - raw-to-normalized functions
  - the Go SDK for writes
  - the Cell routes
- **Front-end API contract:** being written by a design agent from the new TASK-72 design, not today's screens. Outputs: `docs/specifications/platform-api-spec.md` and `platform-api.openapi.yaml`, each endpoint marked live or planned. When it's done, hand it to Codex.
- **SMS build work is on hold until Matt approves the storage design:**
  - repair the backups with `lxml-recover`
  - DuckDB thread list, timing httpfs against opendalfs against a plain download
  - route `sms_routes.py` to the new thread list
  - reference `SMSRAW_OWN_LINES`
  - deploy
  - the Katrina-plus-unknowns run, with sample messages per unknown thread
- **Do not deploy the platform API or the worker from main yet.** `sms_routes.py` still calls `NAMES["scan_workflow"]`, which `names.json` no longer has, so the thread list would break. Auto-deploy is off.
- **Devbox redeploy not done.** The coolify-write deploy returns an empty "MCP server error", so the B2 env isn't verified in the devbox container.
- **Conversation key, still defined in several places** (untouched): engine `derive/smsthreads`, `contextthread`, `firstparty`, `postgres`, `messenger_selection`, and Surreal `fn::sbr_conversation_key`. Runs stored with "~" group keys won't match the new keys.
- **Uncommitted code from other chats** in the tree: `server/studio/*`, ContainerStudio, `activities.go`, `source_location.py`. Leave it.
- **a2a:** a "report who you are" message was sent to the 3 peers (`agent-pid12252`, `2628`, `22504`). None had replied by 15:28.
- **Dead deploy yamls still in `deploy/`** need deleting:
  - `librechat*`
  - `llm-probe*`
  - `metabase`
  - `oauth2-proxy`
  - `portal`
  - `octopoda`
  - `nocodb`

## Tried and failed (do not repeat)

- **Plain-B2-client attachments, then removing the Surreal bucket.** Matt: "a direct connection and then a simple Surreal command is pretty fucking simple." Use Surreal buckets on B2.
- **Asking Matt for docs, or saying something couldn't be done.** Read the official Surreal docs, and check what agents already built.
- **The gate locked on questions and venting,** and missed "yes" in the middle of a message. Fixed.
- **Docs agent commits swept in code.** Commit `54465edb3` deleted `surreal_scan.go`. Now restricted to document files.
- **Briefing the agent to collapse all 4 key definitions.** That was too broad. It was narrowed to the SMS copy path only.

## Next step

1. Get Matt's review and approval of the Surreal storage design.
2. Send the API contract to Codex.
3. Resume the SMS work on the approved design, in this order: repair, the DuckDB thread list, attachments in the cell bucket, deploy, then the Katrina-plus-unknowns sample run.

## Changed this session

The docs-keeper commit is listed in Stele TASK-299:
- ADR: cells are Surreal buckets on B2
- memory notes: read the official docs yourself; the gate stop words
- Engram: "Cells are Surreal buckets; front-end contract"
- Stele TASK-20, TASK-72 and TASK-299 comments
