# Brain deploy on ovh-files: CHAT-INFRA Steps 9–10

> _Byline: Claude Code · Opus 5.5 · 2026-11-11; pointers to the ai_chat v0.2.0 receipt 2026-11-12_
>
> **Plan.** `make-it-work/CHAT-INFRA-plan.md`, Steps 9–10.
>
> **Earlier commits.** `3a9e23c18` (Brain code fixes), `50b4d519e` and `b7958246e` (LiteLLM config and the `brain-extract` route), and `fd51e1aa9` (image, compose and launcher).
>
> **Commits made in this pass.**
> - `c6ba9232a`: `.dockerignore` lets `openapi.json` into the build context.
> - `3f33b1379`: `OPENAI_TIMEOUT_MS` and `OPENAI_MAX_RETRIES` in `deploy/brain.yaml`.
> - This receipt and `AI-CHAT-PACK-v0.2-DRAFT.md`.
>
> **No secret values below.** Files are shown by size, mode and a 16-character sha256 prefix only.

## Result

| What | Value |
|---|---|
| Brain base URL | `http://100.91.190.107:8096`, tailnet only, mapped to container port 8091 |
| Coolify app | `brain`, uuid `gqvp41flx6eri9ltcvdbu32o`, server ovh-files `cn89l8801u8gsginw1rxq5qt`, compose `/deploy/brain.yaml`, base directory `/modules/Probata/probata` |
| Running commit | `6b6a2e33c4e595240649d6a99e5257a7ce261253` (main HEAD at queue time; contains `3f33b1379`) |
| Memory | Limit 3 GiB, swap limit 3 GiB (`HostConfig.Memory=3221225472`). Readings: 1012 MiB idle after the first boot, and about 1.0 GiB through extraction run 1. On the second container, 2.63–2.64 GiB was read at 21:12–21:14 during and around extraction run 2. 1.013 GiB was read at about 21:50, after all 22 pack-eval fixtures, with `RestartCount=0` and `OOMKilled=false`. The cause of the 2.6 GiB peak is not established. |
| Database | surreal-case namespace `brain`, databases `brain_system` and `brain_tenant_context` |
| Tenant (companyId) | `context` |
| API keys | Inside `/data/probata/secrets/brain-runtime/credentials.json` on ovh-files: `admin_key` with scopes read, write, admin, read_pii and read_media, and `agent_key` with read and write. The agent key alone is also in `/data/probata/secrets/brain-runtime/agent-key`, and it matches the bundle. |
| Model route | LiteLLM `http://100.72.169.40:4110/v1`, route `brain-extract`, which serves `nvidia/nemotron-3.5-lightning-30b-a3b` |
| Blob store | B2 `salem-data`, prefix `propria-containers/.brain/<companyId>/<sha256>` |

## Step 0: state found at start

| Check | Command | Result |
|---|---|---|
| Coolify app exists | `coolify.exe --context propria app list`, then `GET /api/v1/applications/gqvp41flx6eri9ltcvdbu32o` | The `brain` app existed on ovh-files, created 2026-11-11 19:35 UTC. Status `exited:unhealthy`. `docker_compose_location=/docker-compose.yaml` (the default, which is wrong). The compose was empty, `limits_memory=0`, and it had **0 deployments**. Its env held only `BRAIN_RUNTIME_ENABLED` (4 characters). |
| main HEAD | `git rev-parse origin/main` | `fa47d70df` |
| Namespace `brain` | `INFO FOR ROOT` and `INFO FOR NS` as `propria_admin` on 8473 | It existed with users `brain_caller` and `brain_deployer`, and no databases. |
| Credential bundle | `stat` on ovh-files | `credentials.json` was present: 505 bytes, mode 0600, owner root, sha256 `e9d406d5cf2fa223`. Its keys are `admin_key`, `agent_key`, `caller_password`, `dav_password`, `deployer_password` and `forget_hmac`. |
| Namespace logins | HTTP `/sql` with `Surreal-NS` and `Surreal-Auth-NS` set to `brain` | `brain_deployer` OK and `brain_caller` OK. The same bundle passwords also log in on ns `analysis`, because the bundle predates the namespace move. |
| Old Brain databases | `INFO FOR DB` per database | `analysis.brain_system`: 92 tables. `analysis.brain_tenant_propria`: 92 tables. `analysis.geo`: 9 tables. |
| LiteLLM `brain-extract` | Strict `json_schema` call from ovh-app with the key at `/data/probata/secrets/search/litellm-key` (50 characters) | 8.0 s. Valid JSON: `{"people": ["Matt Salem", "Katrina Kinzel", "Son (unnamed)"], "events": [{"what": "Pickup", "date": "March 3 2021"}]}` |
| LiteLLM `nemotron-fast` | "Reply with exactly the word: pong" | `'pong'` in 0.4 s |
| LiteLLM `default` | Same prompt, `max_tokens` 400 | **Empty content after 59.8 s.** Not touched, per the brief. |
| Other mounted secrets | `stat` | `litellm-key`: 51 bytes, 0600, sha256 `736bea5cdaa8a506`. `nvidia-api-key`: 70 bytes, 0600, `59bcb107308318d9`. `casebible-b2.json`: 185 bytes, mode 0511, owner uid 10001, `c8f8a573ae0e42f3`, with keys `access_key_id`, `endpoint_url`, `region` and `secret_access_key`. |

## Step 1: deploy

1. **Set the compose location.** `PATCH /api/v1/applications/gqvp41flx6eri9ltcvdbu32o {"docker_compose_location":"/deploy/brain.yaml"}`. Read back as `/deploy/brain.yaml`.
2. **First deploy failed.** `POST /api/v1/deploy?uuid=gqvp41flx6eri9ltcvdbu32o` queued deployment `fzu11bxuaso3eshhc9msqtwt` at `fa47d70df`. It failed at `Dockerfile:35 COPY modules/forks/inite-brain/docs/openapi.json`. `.dockerignore` excluded `modules/forks/inite-brain/*` and never re-included `docs/`.
3. **Fix.** Commit `c6ba9232a` re-includes only `modules/forks/inite-brain/docs/openapi.json`. Pushed to main.
4. **Second deploy finished.** Deployment `kw01jfflrdoelo42qkpoyxbk` finished at `c6ba9232a`, container `brain-gqvp41flx6eri9ltcvdbu32o-20261111T205326`. `docker inspect` showed:
   - status `running`, health `healthy`, `RestartCount=0`;
   - `Memory=3221225472`, `MemorySwap=3221225472`;
   - `SOURCE_COMMIT=c6ba9232a…`, `BRAIN_RUNTIME_ENABLED=true`, `SURREALDB_NAMESPACE=brain`, `OPENAI_CHAT_MODEL=brain-extract`, `BRAIN_COMPANY_ID=context`.
5. **Boot log.** Migrations 0001–0174 were applied to `brain/brain_tenant_context`. `Reset password for scoped user 'brain_caller'`. `evidence s3 store serving: bucket 'salem-data' at https://s3.us-west-004.backblazeb2.com`. `NLI intent classifier disabled`. `local cross-encoder ready (Xenova/bge-reranker-base)`.
6. **Ready.** `curl http://100.91.190.107:8096/ready` returned `{"ready":true,"checks":{"surrealdb":"ok","scopedPool":"ok","embedder":"ok","evidenceStore":"ok"}}`.
7. **Third deploy, after the timeout fix (Step 2, run 1).**
   - Commit `3f33b1379` was pushed. Auto-deploy did **not** fire on that push, even though `is_auto_deploy_enabled=true`.
   - Manual deployment `vyv2nctvwdns89qmq2rpz6wj` finished at `6b6a2e33c` (main HEAD then; `git merge-base --is-ancestor 3f33b1379 6b6a2e33c` is true).
   - Container `…-20261111T210856`: `OPENAI_TIMEOUT_MS=300000`, `OPENAI_MAX_RETRIES=2`, `/ready` true.
8. **Bootstrap.** `brain_runtime_bootstrap.py brain` was **not** re-run, because the namespace, its users and the bundle already existed and logged in.

## Step 2: proof

- **The test input was synthetic.** It used the invented people Dana Whitfield, Sam and Lee Moreno, the phone number `616-555-0142` and the email `lee.moreno@example.com`. It was posted with `POST /v1/ingest/document`, `mode:"sync"`, `contextRef.vertical=ai_chat`, `meta.test_run=brain_deploy_verify_20261111`, using the admin key.
- **Run 1 extracted nothing.**
  - The call returned 201 in 125.6 s, as `source_document:28ptq7sekb9svupb42cw`, with **0 candidates**.
  - Log: `sc-pass T=0.40/0.10/0.70 failed: Request timed out.` The upstream timeout `OPENAI_TIMEOUT_MS` defaults to 30 s, and with 3 retries that is about 120 s. That is why commit `3f33b1379` added the timeout settings.
- **Run 2 extracted.**
  - The call returned 201 in 44.6 s, as `source_document:16vmhywrphmwk1kw8nm5`, with status `committed`.
  - It produced 14 candidates, all 14 committed: 6 entities, 5 facts and 3 edges.
  - The log shows `Extractor returned non-JSON: Unterminated string …` twice. Two of the three self-consistency passes produced truncated JSON, and the third carried the run.
  - Container memory stayed at 2.63–2.64 GiB of 3 GiB during the run.
- **The stored text is unmasked.** `GET /v1/documents/{id}?includeText=1` with the admin key returned 200, with the phone and email present in the chunk text. With the agent key it returned **403** ("includeText requires the brain:read_pii scope").
- **The candidates are unmasked.** `GET /v1/documents/{id}/candidates` with the admin key returned 200 with the phone and email present. The extracted entities include `616-555-0142` and `lee.moreno@example.com` verbatim.
- **Facts read back.**
  - With the admin key, `GET /v1/facts/{id}` returned all 5 facts, for example `aspect: email, statement: lee.moreno@example.com`.
  - `GET /v1/facts/knowledge_fact:oyeve8xr7tu9lwbtsvhj/provenance` returned the episode with its full source text.
  - With the agent key, the `email` fact returned 200, but both `dob` facts returned **404**, along with the provenance route.
- **Quality is low with core predicates only.** People are typed `other`. The date "3 March 2021" and "Sam" were stored as `dob` facts. This is the gap the v0.2 pack and entity types address.
- **B2 write proven through the Brain's own adapter.**
  - `docker exec -i <brain container> python -` ran the compiled `/opt/brain/dist/evidence/storage/s3-storage.adapter.js` with the env from the launcher's `load_secret_files`.
  - `put` returned `s3://context/ac0eca3ada5ce3c9189db2e2aaced3a19587b4658f1cd3b16062691cd1914625`, 78 bytes. `head` returned 78. Read-back sha256 matched.
  - `rclone lsl b2:salem-data/propria-containers/.brain/` shows `78 2026-11-11 21:20:27 context/ac0eca3ada5ce3c9189db2e2aaced3a19587b4658f1cd3b16062691cd1914625`.
  - Document ingest itself writes no blob; text stays in SurrealDB. The HTTP blob route `POST /v1/ingest/evidence-blob` is off: it needs `EVIDENCE_BLOB_UPLOAD_ENABLED`, `EVIDENCE_SUBSTRATE_ENABLED` and `EVIDENCE_QUARANTINE`, which are owner decisions.
- **The ovh-app Brain is off.** `curl http://100.72.169.40:8090/brain/ready` returned `{"detail":"Brain runtime is disabled"}` with HTTP 503. The tool-runtime container env has `BRAIN_RUNTIME_ENABLED=false`.
- **Test data clean-up.**
  - All 5 test facts were retracted with `POST /v1/facts/{id}/retract` (`retractedBy.source=system`), each returning 201.
  - **Purge NOT done.** `openapi.json` has no delete route, but `docs/api.md` lists two hard-delete routes. `POST /v1/entities/:id/forget` deletes facts, edges and embeddings, and keeps an HMAC tombstone that entity resolution does not consult. `DELETE /v1/documents/:id/content` purges stored chunks. Both are irreversible, so they were not run without the owner's go.
  - **Contamination risk.** Until these rows are purged, pilot text naming "Sam", "Grand Rapids", "Dana Whitfield" or "Lee Moreno" may resolve onto the test entities.
  - These rows remain in `brain/brain_tenant_context`, findable by `meta.test_run = 'brain_deploy_verify_20261111'`:
    - documents `source_document:28ptq7sekb9svupb42cw` and `source_document:16vmhywrphmwk1kw8nm5`;
    - their chunks, episodes, candidates and indexer runs;
    - 6 entities: `knowledge_entity:yi6tkbsbddfvglfw3s0t`, `d08e7p6zpq3gjw5ubl9d`, `bbn67x83fk4tfemeafmk`, `ensjdi1x59681am19bvf`, `34v5fysxrab9cp3hmwib`, `54viyz5k6k0t0bqzmqdb`;
    - 3 edges: `knowledge_edge:o0rvsdtrrmrt1khqqg3z`, `4kqn6gkdbvgphjmh3m54`, `kmfjd7i7cpq8mpiluffx`.
  - The probe blob above also remains. None of these were hard-deleted, so the owner decides.

## Step 3: dropping the old Brain databases (owner YES 14:22)

1. **Counts before the drop**, per table (`SELECT count() … GROUP ALL`; the full JSON is `/root/brain_drop_counts_pre.json` on ovh-files):
   - `analysis.brain_system`: 92 tables, 175 records (`schema_migrations` 173, `brain_temporal_meta` 1, `leader_lease` 1).
   - `analysis.brain_tenant_propria`: 92 tables, 174 records (`schema_migrations` 173, `brain_temporal_meta` 1).
   - `analysis.geo`: 9 tables, 80,296 records (`geo_point` 39,974; `geo_next` 19,503; `geo_visit` 7,236; `geo_path` 6,545; `geo_activity` 6,379; `geo_within` 652; `geo_parameter` 6; `geo_source` 1).
2. **Migration 0173 rows, recorded for the parallel 0173 idempotence work:**
   - `analysis.brain_system`: `schema_migrations:xwkj967lo12z7yqfhwn1`, `migrationId 0173`, `0173_temporal_content_history.surql`, `appliedAt 2026-10-30T18:58:18.559869044Z`.
   - `analysis.brain_tenant_propria`: `schema_migrations:zjzh1bkwgnoarl8nsvse`, `migrationId 0173`, same name, `appliedAt 2026-10-30T18:58:31.843629394Z`.
   - The new `brain/brain_tenant_context` applied 0173 again at first boot. The log lists 0173 among the applied migrations.
3. **Backup.**
   - Each database was exported with `GET http://100.91.190.107:8473/export` (`Surreal-NS: analysis`, `Surreal-DB: <db>`), streamed straight into `rclone rcat` as ubuntu and hashed on the way. Nothing was staged on disk.
   - Each B2 object was then streamed back with `rclone cat` and hashed again.

   | Object | HTTP | Bytes | sha256 | B2 read-back |
   |---|---|---|---|---|
   | `b2:salem-data/db_backups/surrealdb/brain-old-drop-20261111/analysis--brain_system.surql` | 200 | 191,726 | `64f82ccde21d0b25dfece21dd5eb6a503ba9ffbc06b607b1e50466177545a4d0` | match |
   | `b2:salem-data/db_backups/surrealdb/brain-old-drop-20261111/analysis--brain_tenant_propria.surql` | 200 | 191,433 | `b5b2bce16038cd9eee218719afc07c0865dad4587c9d0b813d95ea295341b32d` | match |

   - Each export begins `-- OPTION … OPTION IMPORT; … DEFINE FUNCTION fn::cascade_retract…`.
   - Each contains 95 `DEFINE TABLE` lines and 173 distinct `migrationId` values.
   - Earlier copies of the same two databases, from 14:44 that day, are under `surreal-case-full-20261111/`.
4. **Drop.** `USE NS analysis; REMOVE DATABASE brain_system; REMOVE DATABASE brain_tenant_propria;` returned `['OK','OK','OK']`.
5. **Counts after the drop.** `analysis` now holds only the database `geo`. The geo per-table counts are identical before and after (`/root/brain_drop_counts_post.json`; the comparison printed `True`).
6. **Left in place.** The users `brain_caller` and `brain_deployer` on ns `analysis` were not removed. They share passwords with the `brain` namespace users, through the same bundle.

## Step 4: domain packs and eval

- **First install refused.** Installing the seven `propria/pack-selection.json` packs from the image's `/opt/brain/packs` with `POST /v1/admin/packs {manifest}` returned **400 for all seven**. The Brain wants explicit consent:
  - `acceptSources` for `chat_memory`, which declares the native sources `slack` and `telegram` and the external source `propria_context`;
  - `acceptSources` for `relationship` and `ai_chat`, which declare external Propria sources;
  - `acceptModalities` for `file_memory`, `legal`, `mail_memory` and `web_memory`, which declare document and image processing.
- **Second install** used `acceptSources: true` and `acceptModalities: true`, but not `acceptMcpTools`. The results are in the next section.

- **Throttling.** The install route allows 3 calls a minute. Four installs hit 429 and were repeated 25 s apart.
- **Final registry.** `GET /v1/admin/packs` lists seven installed packs, plus the builtin `code_memory` as available.

| Pack | Version | Predicates seeded | Checksum (first 16) | Eval (`POST /v1/admin/packs/<id>/eval`) | Eval time |
|---|---|---|---|---|---|
| chat_memory | 0.1.1 | 159 | `07492d6fc5573d17` | 1/3 (missing `asked`, `blocked_by`) | 125.2 s |
| file_memory | 0.4.1 | 5 | `35fd3858528cdcee` | 2/3 (missing `references`) | 84.0 s |
| legal | 0.4.1 | 5 | `ec0b6b81de47b69d` | 3/5 (missing `governed_by`, `terminates_on`) | 130.1 s |
| mail_memory | 0.1.1 | 5 | `df60c975732617d6` | 1/3 (missing `committed_to`, `decided`) | 132.9 s |
| relationship | 0.2.1 | 118 | `30ac04bfe48bfd25` | 1/4 (missing `commitment`, `tone_preference`, `hypothesis_rejected`) | 143.3 s |
| web_memory | 0.3.1 | 5 | `1c0701a89085be59` | 2/3 (missing `links_to`) | 75.0 s |
| ai_chat | 0.1.0 | 17 | `e2433a6c888c204c` | 0/1 (missing `asserts ~ "meeting"`) | 3.6 s |

- **Total: 10 of 22 fixtures pass.**
- **Malformed JSON during the evals.** The Brain log shows many `Extractor returned non-JSON: Expected ',' or '}' after property value in JSON at position ~3150 (line ~700)` lines. That is about 3,150 characters spread over about 700 lines: degenerate, whitespace-heavy output from `brain-extract` (nemotron-3.5-lightning), cut off mid-object.
- **Model switch, 2026-11-12.** `brain-extract` now runs Nemotron 3 Ultra with room to reason; evals score 17/22 (`docs/receipts/2026-11-12-brain-purge-and-extract-model.md`).
- **The failures look model-bound.** The failed fixtures are missing expected facts. For the six packs whose evals took 75–143 s, malformed output is the likeliest cause. The `ai_chat` eval took 3.6 s with no extractor warning logged between 21:41:45 and 21:41:52, so its cause is not established. Moving `brain-extract` back to Ultra (owner 13:57), or setting a higher `max_tokens` on the route, is the lever. Neither was changed here.
- **Full results** are on ovh-files in `/root/brain_pack_eval_20261111.json` and `/root/brain_pack_eval_20261111_b.json`.
- **v0.2.** `ai_chat` v0.2.0 was approved by the owner (2026-11-12 13:37) and installed the same day: `docs/receipts/2026-11-12-brain-ai-chat-pack-v02.md`.

## Findings for the owner

- **`default` route.** LiteLLM `default` returned empty content after 59.8 s. It was left untouched.
- **Agent key scope.**
  - Observed: the agent key lacks `brain:read_pii`. `includeText` answered 403, both `dob` facts answered 404, and the `email` fact answered 200.
  - The `dob` 404s come from that core predicate's `requiresScope: brain:read_pii`; `piiClass: sensitive` alone gates no fact read, so `ai_chat` facts were never hidden by it (code read, 2026-11-12).
  - Resolved 2026-11-12 (owner ruling 13:37): a pilot key with `brain:read_pii` was minted and stored as `agent_key_pii`; see `docs/receipts/2026-11-12-brain-ai-chat-pack-v02.md`.
- **Memory peak.** The container peaked at 2.63–2.64 GiB of its 3 GiB limit around an extraction, then fell back to 1.0 GiB. The cause is not established, and it is an open risk for batch runs.
- **Truncated JSON and low eval scores.** Two of three extraction passes in the test returned truncated JSON through `brain-extract`. Many eval calls did the same, and the pack evals pass 10 of 22 fixtures.
- **Pack consent.** The seven packs were installed with `acceptSources` and `acceptModalities` set to true. That was Claude's call, from the brief's "install the domain packs". `GET /v1/admin/source-connections` answers 404 (the source-plane surface is off), so the declared native `slack` and `telegram` sources cannot connect. Any pack can be removed with `DELETE /v1/admin/packs/<id>`.
- **Auto-deploy did not fire.** It did not trigger on a push to main, although it is enabled.
- **Test rows.** Purged on 2026-11-12 with the owner's go (23:32): `docs/receipts/2026-11-12-brain-purge-and-extract-model.md`.
- **The pack evals ran after the sync proof.** The Step 2 extraction used the core predicates only. The `ai_chat` eval took 3.6 s with no extractor warning in that window, which is not explained by the malformed-JSON pattern; its cause is not established.
- **Migration 0173.** The two old `schema_migrations` rows for 0173 now exist only in the B2 exports. The new `brain/brain_tenant_context` applied 0173 at first boot, so a database that has applied 0173 exists again.
