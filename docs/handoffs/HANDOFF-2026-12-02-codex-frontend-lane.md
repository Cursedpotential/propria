# HANDOFF 2026-12-02: Codex front-end lane

> _Byline: Claude Code · Opus 5.5 · 2026-12-02. The owner asked for this at 10:59 EST._

Session: 8923beba-efd1-44aa-b137-7e9dd0d008cc
STATUS: PARTIAL. The backend contract is still being built on the Claude side.

## RULINGS (owner, verbatim)

- 10:52: "workbench is getting rebuilt get the backend working then we can worryu about the front end it all needs to be a siingle apiu callable from work bench or agent or mcp"
- 10:53, to Codex: "you should wait claude is rewriting th sms"
- 10:57: "yea claude is backend codex front" / "anything that would be a "display" can be read to this surface" accept is just another api rest command uppon my approval"
- The single API is already settled. See the OWNER — November 29 rulings in `docs/specifications/PRP-002_System_Architecture.md` §1.
- Brain: "if brain is going away remove the fucking code". Until a flow is working and live, any open or failed run gets cleared: "a failed run means a refactor means start over".

## Your lane: the front end only

- **Build screens that read from the one platform API.** Write no backend, no Surreal writes and no workflow code. If a screen needs data the API doesn't serve, ask the Claude backend lane for that API operation.
- **Accept, approve and reject are plain REST calls** to that API, made only when Matt clicks. The UI never decides anything for him.
- **The front end is being rebuilt.** Follow the TASK-72 plan (`docs/handoffs/HANDOFF-2026-11-30-task72-ui-plan-for-codex.md`) and the 11-28 UI/UX audit in `docs/design/ui-ux-audit-20261128/`. Reuse application donors only.
- **TASK-22 extraction backend now belongs to the Claude lane.** Your part of TASK-22 is the review screens that sit on its API.

## What the backend is delivering (Claude lane)

**SMS raw copy.** SBV parses the backup and copies the selected threads into SurrealDB `analysis/raw`.
- One table per run, named by the run_id. Row id = row index, and each row holds SBV's fields exactly.
- Companion tables: `<run_id>_import_records`, `<run_id>_import_attachments` and `<run_id>_import_attachment_references`.
- A `run` table holds one row per run.
- Attachments are stored on B2 in the package folder through a Surreal file bucket. Attachment rows hold links, never bytes.
- Commits: `28da6837f`, `849db44d9`, `47745892d`.
- Live run: Katrina Kinzel's thread +18103533592 is `run_2642174d82e9`, with 4,011 rows (158 SMS, 3,853 MMS).

**API operations being built.** Each one is callable from the Workbench, agents and MCP:
1. List sources and their threads, for the checkbox list.
2. Copy the selected threads to a new run. It returns run_id and counts.
3. Read a run: its rows, and its attachments as links.

**The contract** (inputs, outputs and errors) for each operation will be published in the platform OpenAPI before you build on it. Don't build against guesses.

**Next on the backend:** the extraction pipeline into the P3 review hold, plus the held-candidate store, which still waits on Matt's approval.

## Planned endpoints (start building against these)

> **Update, 2026-12-02 (TASK-299 part C, Claude Code · Opus 5.5):** the one contract is
> `modules/Probata/probata/docs/contracts/platform-api.md`, and the platform API serves it at `/openapi.json`.
>
> **Served now:**
> - `GET /v1/activity` and `GET /v1/activity/{workflow_id}`
> - `/v1/sms/*`. Reads are lookups, and the copy runs on the worker; the starter is deleted. The attachment content route streams
>   the file from B2. `link` in an attachment row is the file's B2 key, and `/sources` no longer returns `message_count`.
> - `/v1/review/*`: Matt's P1/P2/P3 decisions, clear, pending and the rest.
>
> **Repoint from `/api/review/*` to `/v1/review/*`.** It takes the same bodies and gives the same answers; `/api/review` is now a
> hidden alias that goes away.
>
> **Decision POSTs pass Workbench identity.** The browser keeps sending its session as today. Errors on `/v1` are
> `{error, detail}`.
>
> MCP generation is deferred (Matt 12:16).
>
> The rest of the starter-backed `/api/*` routes (proffer previews, repairs, context, case identity, uploads) answer 503
> until they are folded into `/v1`.

**These are planned, not built.** The final contract will land in the platform OpenAPI. Paths and field names may shift slightly, but the operations and shapes will not. Build behind one small client module so a rename touches one file.

**Rules for every endpoint:**
- Every endpoint lives on the platform API (`/v1/*`).
- Every endpoint is also an MCP tool, generated from the API.
- Errors come back as JSON `{error, detail}`, and the UI shows them loudly.
- Lists page with `?cursor=&limit=`.

### SMS raw copy (built: contract in modules/Probata/probata/docs/contracts/sms-raw-copy.md)

Differences from the table below: lists return `{items:[...]}`; `/sources` has no `backup_date` and `message_count` is null until the first thread listing; `POST /runs` returns before the copy finishes (`status: running`, zero counts; read the run for final counts); threads give `participants` and `names`, with no alias lookup yet; the messages cursor is the last row index.


| Method | Path | Body / query | Returns |
|---|---|---|---|
| GET | `/v1/sms/sources` | — | backups: `source_id`, file name, B2 address, size, message count, backup date |
| GET | `/v1/sms/sources/{source_id}/threads` | — | threads: `thread_key`, participants (number + name from the alias table), SMS and MMS counts, first and last date |
| POST | `/v1/sms/runs` | `{source_id, thread_keys[]}` | `{run_id, counts:{messages, attachments}, tables[]}`. This is the "Send to Surreal" action. |
| GET | `/v1/sms/runs` | `?source_id=` | runs: `run_id`, source, threads, counts, created_at |
| GET | `/v1/sms/runs/{run_id}` | — | the run row |
| GET | `/v1/sms/runs/{run_id}/messages` | `?cursor=&limit=` | the raw rows, with SBV fields as-is, in index order |
| GET | `/v1/sms/runs/{run_id}/attachments` | — | attachment rows: index, message index, file name, MIME type, `link` |
| GET | `/v1/sms/runs/{run_id}/attachments/{index}/content` | — | the file stream. Use it for `<img>`, `<video>` and downloads. |
| PUT | `/v1/sms/runs/{run_id}/holder` | `{device_owner, backup_holder}` | **Later.** It records Matt's answer. Plan a form for it, but don't build it yet. |

### Extraction and P3 review (after SMS)

| Method | Path | Body / query | Returns |
|---|---|---|---|
| POST | `/v1/extraction/runs` | `{sms_run_id, thread_key}` | `{extraction_run_id}` |
| GET | `/v1/extraction/runs/{id}` | — | stage-by-stage status, counts, cost and time, and a loud error if one occurred |
| GET | `/v1/review/queue` | — | everything waiting on Matt, across flows |
| GET | `/v1/review/candidates` | `?extraction_run_id=&status=&type=` | typed objects (assertion, event candidate, observation, recollection, thought, question, evidence lead) |
| GET | `/v1/review/candidates/{id}` | — | the candidate, its exact source span text, the surrounding conversation stretch, and the source run and row indexes |
| POST | `/v1/review/candidates/{id}/decision` | `{action: accept\|reject\|edit, edited?, note?}` | the stored decision. **Call it only on Matt's click.** |

### Runs and activity

| Method | Path | Returns |
|---|---|---|
| GET | `/v1/activity` | open work and its state: running, waiting on Matt, or failed |
| POST | `/v1/activity/{id}/cancel` | the cancelled run. A failed run is cleared and restarted, never patched. |

## Front-end work waiting on those contracts

- **SMS:** a source and thread list with checkboxes, "Send to Surreal" calling operation 2, a run view calling operation 3 with attachment links that open, and failures shown loudly.
- **Review (P3):** candidates beside their exact source text, with Accept and Reject as API calls. The test, from your own proposal: Matt can open a candidate, see what it says and where it came from, and decide without reading raw workflow data.

## DEAD (do not use)

- Superindex, Weaviate, Neo4j, Agno, AgentOS, Xplorer, walks, Portkey, Authentik, Keycloak, Infisical, n8n, LibreChat, llm-probe, and the old portal with its oauth2-proxy.
- The Brain is being removed.
- See `docs/DEAD-PIVOTED.md`.

## BLOCKED ON OWNER

- Approval of the held-candidate table, needed for P3 to show the new extraction output.

## References

- Stele project `propria-bhian`: TASK-21 (SMS), TASK-22 (extraction), TASK-72 (UI plan).
- A read-only review of the backend against the Nov 29 spec is running on the Claude side. Its front-end findings will be posted on TASK-72.
