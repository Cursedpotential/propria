# HANDOFF: single API and SMS raw copy (2026-12-02)

Session: 8923beba-efd1-44aa-b137-7e9dd0d008cc
Task: Stele TASK-299 (P0). Matt's words: "NOTHING CAN BE DONE RIGHT TILL THAT FUCKING DONE" / "THERES NO OTHER FUCKING TASK TILL THATS RIGHT" / "EVERYTHING GETS CHECKED AGAINST EVERYTHING BEFORE".

## Where it stands

### Done and verified

**Deleted Coolify apps.** These went at 12:13:
- brain, workbench (old), intake-engine, parser-activity-runtime
- proffer-starter, tool-gateway, probata-tool-runtime, propria-mcp-runtime, propria-tool-runner
- casebible-inventory-refresh

Earlier today:
- librechat, librechat-mongo, llm-probe, llm-probe-ui
- keycloak, infisical, data-weaviate-native-v1
- the crewai and unity trial services

What is left: the platform API, proffer-worker, and the data and infrastructure apps.

**Routes, DNS and code removed.** Commits `ca74b4939`, `bfbb9a6a2`, `e759f8da6`, `5790c5835`, `a213d57ed`, `caf262b06`. This covered the Brain fork, `modules/tool-runner`, and the deploy files for the deleted apps. The `int.` names redirect http to https.

**Coolify sentinel on ovh-files.** It had been failing because the container cannot resolve the `ts.net` name. Its push URL is now `https://coolify.int.mitechconsult.com`. Verified: pushes succeed and statuses are current.

**Shared variables.**
- About 95 project shared variables now exist. Secrets are locked: B2 (master and scoped), R2, provider keys, database and Surreal passwords, and the ContextForge secrets.
- 17 apps were rewired to `{{project.X}}`.
- Conflicts were resolved:
  - The platform API's OpenRouter key was the rejected one; it now uses the valid key.
  - LITELLM_MASTER_KEY now comes from the gateway.
- Dead and invalid keys moved to `~/.secrets/_stale`.
- Commits `81fab42e5`, `9078e4338`, `aa93be9a2`.

**One platform API (Part C).** Commits `e3d83e468`, `283837873`, `661223596`, `96a381fd7`, `09dab86db`, `59b89f858`, `388811041`.
- There is one Temporal bridge, and `GET /v1/activity` works.
- `/v1/review` holds the decision routes with one owner check (`server/decider.py`).
- SMS reads are plain lookups.
- The copy is a worker workflow. It moves attachments to B2 in the package folder with the existing B2 client, and the API streams them.
- Test copy `run_5bf596951dde` (a Boost thread): 2 messages and 2 PDFs, both open.
- Contract: `modules/Probata/probata/docs/contracts/platform-api.md` and `sms-raw-copy.md`.

**Rulings placed in their homes.** Commit `54465edb3`:
- ADR `docs/decisions/2026-12-02-sms-raw-copy-run-tables.md`
- the secrets/URL rule in `docs/specifications/standards/engineering.md`
- root `AGENTS.md` hard rule 7 ("check everything against everything")
- three memory notes
- Engram `conv_kmUCxJcjNyKQzb6DZ7pWw`

**Session gate hook fixed.** Agent and system messages no longer lock or unlock it (`~/.claude/hooks/session_gate.py`).

### Not done or not verified

**SMS thread list.** The current code reads lines with a regex: 16 s, 113 Boost threads, matching SBV. Matt ruled: use the existing XML repair tool. That is `server/tools/repair`, `lxml-recover` at `engines.py:52`.
- Store the repaired copy beside the original.
- Read it with DuckDB webbed `read_xml`.
- Drop the regex template.

Part C is doing this now. Check its TASK-299 comment for where it stopped. webbed fails on the raw backups with "invalid XML".

**About 40 dead Workbench `/api` routes.** These were starter-backed and are now broken. Matt still has to choose an approach:
- (A) rewrite in Python
- (B) Go as workflows
- (C) port only what Codex's new screens need and delete the rest (recommended)

**Katrina's old run `run_2642174d82e9`.** Its attachment paths point to files that no longer exist. It goes when Matt makes the full thread selection: one run, one table.

**Host-secret file mounts and literal IPs** in `exec.yaml`, `proffer-worker.yaml` and a few other deploy yamls still need moving to shared variables.

**Dead Keycloak, Authentik and Logto-JWT env rows** are still on some Coolify apps.

**legal-workspace** will not redeploy: `LEGAL_OIDC_AUDIENCE` is empty. This was the case before today.

**Docstore** is suspended as recall (Matt) until it works.

## Tried and failed (do not repeat)

- **Surreal file bucket on B2 for attachments.** Needed keys in the database and a redeploy. Matt rejected it: "simplest route". Use the existing B2 client.
- **Presigned public B2 links.** Rejected: "I didn't know that meant opening up a public link."
- **A Temporal workflow for every SMS read.** It produced failed workflows. Reads are lookups.
- **SBV full parse for the thread list.** 100 s, because it downloads and decodes everything.
- **Saying credentials couldn't be set.** Agents built the secret files and `scripts/coolify_shared_vars.py`. Check what exists first.
- **Committing without a pathspec.** Commit `bfbb9a6a2` swept in another agent's staged deletions. They were approved, so it was kept.

## Update at 14:53: Part C final

**State.** Part C reverted the regex thread list, which was never deployed, in `05ec1db05`. Main matches what is deployed. The live thread list is still the SBV scan workflow, about 97 s for Boost.

**Order for the thread list:**
1. Run each backup once through `lxml-recover` (`server/tools/repair/engines.py:52`, `chunkers.iter_xml`).
2. Store the repaired XML beside the original in the package folder, and record it on the source.
3. Read the repaired XML with DuckDB webbed `read_xml`. Measure httpfs first. Matt pointed at `duckdb_opendalfs` as an alternative B2 reader; test it too. httpfs pulled only 60 MB in 8 minutes, while boto3 downloads the whole 800 MB in 11 s.
4. Apply SBV's key rule. The Python port is in `a0996c30f` (`server/api/sms_threads.py`), matched SBV on both backups, and can be restored from there.
5. Delete `sms_raw_scan_workflow`.

**Other open items:**
- `SMSRAW_OWN_LINES` exists as a shared variable, but no app references it. The worker yaml still holds the literal.
- The group-MMS thread key from SBV runs the numbers together and is unreadable.
- Delete the devbox directory `/home/kasm-user/work/task299-api` (3 GB).

## Next step

Read Part C's last TASK-299 comment. Finish the thread list through the repair tool and webbed. Then ask Matt for the slice-4 choice (A, B or C), and for his thread selection for the full SMS run.

## Changed this session

- `docs/DEAD-PIVOTED.md`: deleted apps, the Brain, the MCP hub, DNS, Docstore suspended
- `docs/specifications/PRP-002_System_Architecture.md` §1: Claude backend, Codex front end, accept is an API call
- `docs/decisions/2026-12-02-sms-raw-copy-run-tables.md`
- `docs/specifications/standards/engineering.md`: every secret and URL is a Coolify variable
- `AGENTS.md` hard rule 7
- `docs/planning/backend-review-vs-nov29-spec-20261202.md`
- `docs/handoffs/HANDOFF-2026-12-02-codex-frontend-lane.md`: the Codex prompt and planned endpoints
- Stele: TASK-299 (new, P0), TASK-21, TASK-22, TASK-33, TASK-72
- DuckDB extension review by stage (Matt's SVG, reviewed 2026-12-02). Not yet written into the extraction brief. Matt said webbed is not the only extension that matters.
