# Codex: backend slice 1 (Cells, Apply, thread list)

Session: 120eb2de-9ecf-4486-a705-706f60ad394d · Stele TASK-299 / TASK-20 (propria-bhian) · Matt 2026-12-02 16:26 "give me a backend slice prompt for codex", 16:52 "go".

Execution update: [Live API cutover, Cell creation, B2 repairs, and November copy outcome](HANDOFF-2026-12-02-task299-api-cutover-sms.md).

## Rules

- **Branch and commits:** commit straight to main with explicit pathspecs only, then push. No branches.
- **Testing:** live testing only, against real services and real data, with no mocks.
- **Where heavy work runs:** heavy builds and tests go on the devbox: `ssh ovh-files-ts`, then `docker exec devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913`, working copy `/home/kasm-user/work/t299b/p`.
- **Configuration:** every secret and URL is a Coolify project shared variable (`scripts/coolify_shared_vars.py`). No hardcoding, patches, caps, retries or fallbacks.
- **Hands off:** Claude is changing the SMS copy right now (`modules/engine/smsraw/*` and `forks/sbv/internal/surreal_sink.go`). Don't edit those files.

## Read first

- **The contract:** `docs/specifications/platform-api-spec.md` and `platform-api.openapi.yaml`, latest version 8a9d91737. Match them.
- **The decisions:** `docs/decisions/2026-12-02-cells-are-surreal-buckets-on-b2.md`, all sections, including the Cell route rulings (15:41 to 16:22) and the SMS naming.
- **One database:** `docs/decisions/2026-12-02-one-analysis-database.md`. Cells move to `analysis/main` later. Don't wait for that: build on today's Container Studio database, `container_studio/workspace` via `CS_DB_*`. The later copy keeps the ids.
- **Storage answers:** `docs/decisions/2026-12-02-storage-design-answers.md`.
  - Q7: no bucket permission restriction.
  - Q8: no presigned links.
  - N8: no access-control lists.
- **Adoption contract and kit:** `modules/Consignatio/docs/contracts/adoption-and-placement.md`, plus the ContainerStudio kit (`membership.py`, `workspace.py`, `api.py`, `membership_api.py`, `naming.py`).
- **Platform API:** `modules/Probata/probata/server/studio/*` and `server/api/*`. That includes `decider.py` (the owner check), `temporal_bridge.py` and `/v1/activity`.

## Already in the tree, uncommitted

These belong to the Apply path. Build on them. Run `git diff` before you touch them; if they've changed since, stop.

- **`server/studio/source_location.py`:** pins a selected source using its saved path plus one B2 HEAD. There is no Unity search. Matt 12:44: "When I say this is a package, all the searching stops."
- **Switched over to `source_location`:** `placement.py`, `steps.py`, `mount.py`, `pystep.py` and `engine/studioproposal/activities.go`.
- **ContainerStudio `workspace.py`:** `remove_cell()`.

## Build these /v1 routes on the platform API

1. **`POST /v1/cells`**
   - **Request:** `{name, description?, request_key}`.
   - **Response:** 201 `{cell_id, name, description, home_folder, b2_prefix, bucket, approved_by, created_at}`.
   - **Field rules:**
     - `name` is the Container Studio label: `A-Za-z0-9_-` only, unique ignoring case.
     - `approved_by` comes from the authenticated owner.
     - `description` is a new field on the cell head.
     - The same `request_key` returns the same cell.
   - **Then define the bucket:** on the API's root Surreal session, **in `analysis/main`**, run `DEFINE BUCKET IF NOT EXISTS <ctr_id> BACKEND "global://vault/propria-containers/<home_folder>"`.
     - `home_folder` is the stored `<Label>__<ctr_id[:12]>`. It is **never the cell id**.
     - If defining the bucket fails, call `discard_new()` on the cell.
2. **`GET /v1/cells` and `GET /v1/cells/{id}`:** include `description`, `home_folder` and the packages.
3. **Candidate/source read:** returns each file's saved `occurrence_id` and its pinned `source_version_id`. Today's candidate detail doesn't return them.
4. **`POST /v1/cells/{id}/packages` (Apply)**
   - **Request:** `{name, description?, request_key, expected_membership_revision, members:[{occurrence_id, shown_version_id}]}`.
   - **Returns:** 202 `{operation_id}`, tracked through `/v1/activity`.
   - **409:** when a member's version doesn't match, or when the revision is stale.
   - **Order:** adopt first (membership edit, accept, `approved_by` = the owner), then place (placement plan plus the move workflow).
   - **Retry:** if placement fails, the adoption is kept, and the same `request_key` resumes.
   - **Receipt:** `membership_revision`, `plan_digest`, `receipt_id`, and for each member its `b2_key` and `bucket_file`.
   - **Package description:** a new field.
5. **`PATCH /v1/cells/{id}` and `PATCH /v1/packages/{id}`:** body `{description}`. `null` clears it.
6. **`DELETE /v1/cells/{id}`:** runs on `remove_cell()`. It hides leftover B2 files (doesn't delete them), except `kept_files`.

## Fix on main first, then deploy

`server/api/sms_routes.py:125` calls `NAMES["scan_workflow"]`, which was removed from `modules/engine/smsraw/names.json`. **Rebuild the SMS thread list:**
- Repair the backup with `lxml-recover` (`server/tools/repair`), and store the repaired copy beside the original at `/<package>/repaired/<original name>`.
- Read it with DuckDB `webbed` `read_xml`.
- Apply SBV's thread-key rule: group keys are their sorted numbers joined with `,`.
- Claude is timing the B2 reader (httpfs vs opendalfs vs a plain download); use the winner Claude posts on TASK-299.

**SMS copy is done on Claude's side** (commits c2ce673da and 012d4fa3b, tested live). Three changes in `sms_routes.py` still need to match it:
- **`sms_routes.py:67`:** replace the hardcoded `analysis`/`raw` with `SURREAL_ANALYSIS_NS`/`SURREAL_ANALYSIS_DB`. Both are shared variables, and their value is `analysis/main`.
- **`POST /v1/sms/runs`:** send `cell_id` (`ctr_…`) to `sms_raw_start_workflow` as the StartRequest field `cell_id`. Without it, Prepare errors.
- **Reading attachments:** the attachments reader and the content route read each row's `bucket_file` (`file::get`/`file::head`), not `stored_path` or the B2 client.

**The deployed thread reader** uses each verified version of the repaired XML in B2. The normal thread-list request streams a repair through lxml when there is no verified repair, then DuckDB Webbed reads its in-memory thread projection. Both backups completed this flow.

**Re-copy, right before you deploy.** Cells and platform data were copied into `analysis/main` at 17:10 (commit c2e973b81), and the config now points there (`CS_DB_*`, `SURREAL_CASE_*`, `PLATFORM_STORE` = analysis/main). The live services kept writing to the old databases until the deploy, so before deploying:
- Stop the worker.
- Empty each target table in `analysis/main`, then re-copy it from `container_studio/workspace` (all 17 tables) and from `propria/platform` (context_record, intermediate_*, agent_chat_session, package_chunk_plan, schema_*, context_*). An `INSERT` fails on an existing id, which is why each table is emptied first.
- Check that the row counts match.
- Use the same `surreal export --only --tables … --records true --database-definition false | surreal import` method.

The server code that still hardcodes `propria/platform` (design §8 list) moves to the shared variables in this slice too.

**Then deploy** the platform API and the worker from main, and verify both live.

## Live run, after a verified deploy

**Verified Studio revision 5.** The cell `sms` is `ctr_d9feba22c8f10210714f39ab3ffd2dd3`. Studio approved proposal `prop_49c7703da27af42a1352531d5051f2ff` and completed placement `placement_862aff1bdf46a0ee81281514fc4225a1`. Both Package documents record their B2 destination version IDs. The bucket returned both originals, both `.PACK/package.yaml` files and both `.PACK/manifest.json` files:
- `sms_20251021/sms-20251021220238.xml` (802,558,289 bytes)
- `sms_20251102/sms-20251102230302.xml` (987,064,739 bytes)

**Its bucket is defined in `analysis/main`:** `DEFINE BUCKET ctr_d9feba22c8f10210714f39ab3ffd2dd3 BACKEND "global://vault/propria-containers/ctr_d9feba22c8f10210714f39ab3ffd2dd3"`. `file::head` reads both XML files through it.

**The empty cell made today (`ctr_aef561c8…`) is gone.** Don't use that id.

- **a. Leave `matt_sms_boost` and `chatgpt` alone** (Matt 17:22).
- **b. Package rename and move completed** through Studio's approved rename and `move_approved`.
- **c. Still open: the cell's B2 folder is named by its id,** which is the known bug. Moving it to `sms__<id12>` and redefining the bucket is its own step.
- **d. Thread list and Katrina:** both live thread reads returned 200 and produced versioned B2 repairs. The approved November run `run_87d804a9c8eb` failed with `unexpected EOF` and retained partial data. Follow the linked execution update before starting another copy.
- **e. Cell routes:** Create, Apply, PATCH, and DELETE are deployed. Owner-authenticated `POST /v1/cells` created `katrina_data` and the live list, detail, and native `.CELL/` files read back successfully. A separate Apply test awaits a source with a saved pin retrievable through the normal API.

## Report on TASK-299

Include:
- commits
- routes, each marked live/verified or not
- test output
- deploy and live-run evidence
- anything you stopped on
- "things I added that Matt didn't say"
